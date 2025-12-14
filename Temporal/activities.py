"""
Temporal Activities for report generation.
Each activity is a single unit of work that can be retried independently.
"""

import os
import pandas as pd
import structlog
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from io import BytesIO

from temporalio import activity
from sqlalchemy.orm import Session

from config import settings
from database import db_manager, execute_stored_procedure
from models import (
    ReportConfig,
    ReportParameter,
    ReportEmailSettings,
    ReportRecipient,
    ReportFile,
    WorkflowExecutionLog,
)


logger = structlog.get_logger(__name__)


@dataclass
class ReportData:
    """Data class for report information."""

    report_id: int
    report_name: str
    parameters: Dict[str, Any]
    email_enabled: bool
    encryption_enabled: bool
    archive_enabled: bool
    ftp_enabled: bool
    stored_procedure: str
    output_files: List[Dict[str, str]]
    email_settings: Optional[Dict[str, Any]] = None
    recipients: Optional[List[Dict[str, str]]] = None


@dataclass
class ReportExecutionResult:
    """Result of report execution."""

    success: bool
    report_id: int
    execution_id: int
    generated_files: List[str]
    row_count: int
    error_message: Optional[str] = None


# ============================================================================
# DATA FETCHING ACTIVITIES
# ============================================================================


@activity.defn(name="fetch_report_config")
async def fetch_report_config(report_id: int) -> ReportData:
    """
    Fetch report configuration from database.

    Args:
        report_id: Report ID to fetch

    Returns:
        ReportData object with full configuration

    Raises:
        ValueError: If report not found or inactive
    """
    activity.logger.info(f"Fetching report config", report_id=report_id)

    try:
        with db_manager.get_session() as session:
            # Fetch report config with all relationships
            report = session.query(ReportConfig).filter(ReportConfig.report_id == report_id).first()

            if not report:
                raise ValueError(f"Report with ID {report_id} not found")

            if not report.is_active:
                raise ValueError(f"Report {report.report_name} is inactive")

            # Build parameters dict
            parameters = {
                param.param_name: param.param_default_value for param in report.parameters
            }

            # Build output files list
            output_files = [
                {
                    "file_name": file.file_name,
                    "file_format": file.file_format,
                    "stored_procedure": file.stored_procedure,
                }
                for file in report.files
            ]

            # Get stored procedure from first file (assuming all use same SP)
            stored_procedure = report.files[0].stored_procedure if report.files else None

            if not stored_procedure:
                raise ValueError(f"No stored procedure defined for report {report_id}")

            # Build email settings if enabled
            email_settings = None
            recipients = None

            if report.enable_email and report.email_settings:
                email_config = report.email_settings[0]
                email_settings = {
                    "sender": email_config.sender or settings.email.username,
                    "subject": email_config.subject,
                    "body": email_config.body,
                }

                recipients = [{"email": rec.email, "type": rec.type} for rec in report.recipients]

            report_data = ReportData(
                report_id=report.report_id,
                report_name=report.report_name,
                parameters=parameters,
                email_enabled=report.enable_email,
                encryption_enabled=report.enable_encryption,
                archive_enabled=report.enable_archive,
                ftp_enabled=report.enable_ftp,
                stored_procedure=stored_procedure,
                output_files=output_files,
                email_settings=email_settings,
                recipients=recipients,
            )

            activity.logger.info(
                "Report config fetched successfully",
                report_id=report_id,
                report_name=report.report_name,
            )

            return report_data

    except Exception as e:
        activity.logger.error("Failed to fetch report config", report_id=report_id, error=str(e))
        raise


@activity.defn(name="execute_report_query")
async def execute_report_query(
    report_data: ReportData, runtime_parameters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Execute the stored procedure to get report data.

    Args:
        report_data: Report configuration
        runtime_parameters: Optional runtime parameters to override defaults

    Returns:
        Dictionary with data and metadata
    """
    activity.logger.info(
        "Executing report query",
        report_id=report_data.report_id,
        procedure=report_data.stored_procedure,
    )

    try:
        # Merge default and runtime parameters
        params = report_data.parameters.copy()
        if runtime_parameters:
            params.update(runtime_parameters)

        # Convert NULL string to None
        params = {k: None if v == "NULL" else v for k, v in params.items()}

        with db_manager.get_session() as session:
            # Execute stored procedure
            results = execute_stored_procedure(session, report_data.stored_procedure, params)

            activity.logger.info(
                "Report query executed successfully",
                report_id=report_data.report_id,
                rows_returned=len(results),
            )

            return {
                "data": results,
                "row_count": len(results),
                "execution_time": datetime.utcnow().isoformat(),
            }

    except Exception as e:
        activity.logger.error(
            "Failed to execute report query", report_id=report_data.report_id, error=str(e)
        )
        raise


# ============================================================================
# FILE GENERATION ACTIVITIES
# ============================================================================


@activity.defn(name="generate_report_files")
async def generate_report_files(report_data: ReportData, query_result: Dict[str, Any]) -> List[str]:
    """
    Generate report files in various formats.

    Args:
        report_data: Report configuration
        query_result: Query execution results

    Returns:
        List of generated file paths
    """
    activity.logger.info(
        "Generating report files",
        report_id=report_data.report_id,
        file_count=len(report_data.output_files),
    )

    try:
        # Create output directory if it doesn't exist
        output_dir = Path(settings.storage.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Convert data to DataFrame
        df = pd.DataFrame(query_result["data"])

        if df.empty:
            activity.logger.warning("No data returned from query", report_id=report_data.report_id)

        generated_files = []

        # Generate each requested file format
        for file_config in report_data.output_files:
            file_format = file_config["file_format"]
            file_name = file_config["file_name"]

            # Add timestamp to filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            name_parts = file_name.rsplit(".", 1)
            if len(name_parts) == 2:
                timestamped_name = f"{name_parts[0]}_{timestamp}.{name_parts[1]}"
            else:
                timestamped_name = f"{file_name}_{timestamp}"

            file_path = output_dir / timestamped_name

            # Generate file based on format
            if file_format == "CSV":
                df.to_csv(file_path, index=False, encoding="utf-8-sig")
            elif file_format == "XLSX":
                df.to_excel(file_path, index=False, engine="openpyxl")
            elif file_format == "PDF":
                # PDF generation would require more complex logic
                activity.logger.warning("PDF generation not yet implemented")
                continue
            else:
                activity.logger.warning(f"Unsupported file format: {file_format}")
                continue

            generated_files.append(str(file_path))
            activity.logger.info(
                "File generated successfully", file_path=str(file_path), format=file_format
            )

        activity.logger.info(
            "All report files generated",
            report_id=report_data.report_id,
            files_count=len(generated_files),
        )

        return generated_files

    except Exception as e:
        activity.logger.error(
            "Failed to generate report files", report_id=report_data.report_id, error=str(e)
        )
        raise


# ============================================================================
# EMAIL ACTIVITIES
# ============================================================================


@activity.defn(name="send_report_email")
async def send_report_email(report_data: ReportData, file_paths: List[str]) -> bool:
    """
    Send report via email with attachments.

    Args:
        report_data: Report configuration
        file_paths: List of file paths to attach

    Returns:
        True if email sent successfully
    """
    activity.logger.info(
        "Sending report email",
        report_id=report_data.report_id,
        recipient_count=len(report_data.recipients or []),
    )

    if not report_data.email_enabled or not report_data.recipients:
        activity.logger.info("Email not enabled or no recipients configured")
        return False

    try:
        import aiosmtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        from email.mime.application import MIMEApplication

        # Prepare email message
        msg = MIMEMultipart()
        msg["From"] = report_data.email_settings["sender"]
        msg["Subject"] = report_data.email_settings["subject"]

        # Separate recipients by type
        to_recipients = [r["email"] for r in report_data.recipients if r["type"] == "To"]
        cc_recipients = [r["email"] for r in report_data.recipients if r["type"] == "Cc"]
        bcc_recipients = [r["email"] for r in report_data.recipients if r["type"] == "Bcc"]

        msg["To"] = ", ".join(to_recipients)
        if cc_recipients:
            msg["Cc"] = ", ".join(cc_recipients)

        # Add body
        body = report_data.email_settings["body"]
        msg.attach(MIMEText(body, "plain"))

        # Attach files
        for file_path in file_paths:
            if os.path.exists(file_path):
                with open(file_path, "rb") as f:
                    attachment = MIMEApplication(f.read())
                    attachment.add_header(
                        "Content-Disposition", "attachment", filename=os.path.basename(file_path)
                    )
                    msg.attach(attachment)

        # Send email
        all_recipients = to_recipients + cc_recipients + bcc_recipients

        await aiosmtplib.send(
            msg,
            hostname=settings.email.host,
            port=settings.email.port,
            username=settings.email.username,
            password=settings.email.password,
            use_tls=settings.email.use_tls,
            recipients=all_recipients,
        )

        activity.logger.info(
            "Email sent successfully",
            report_id=report_data.report_id,
            recipient_count=len(all_recipients),
        )

        return True

    except Exception as e:
        activity.logger.error("Failed to send email", report_id=report_data.report_id, error=str(e))
        raise


# ============================================================================
# LOGGING ACTIVITIES
# ============================================================================


@activity.defn(name="log_workflow_execution")
async def log_workflow_execution(
    workflow_id: int, status: str, started_at: datetime, error_message: Optional[str] = None
) -> int:
    """
    Log workflow execution to database.

    Args:
        workflow_id: Workflow configuration ID
        status: Execution status (Success, Failed, Running)
        started_at: Start timestamp
        error_message: Error message if failed

    Returns:
        Execution log ID
    """
    activity.logger.info("Logging workflow execution", workflow_id=workflow_id, status=status)

    try:
        with db_manager.get_session() as session:
            log_entry = WorkflowExecutionLog(
                workflow_id=workflow_id,
                run_status=status,
                error_message=error_message,
                started_at=started_at,
                finished_at=datetime.utcnow() if status in ["Success", "Failed"] else None,
            )

            session.add(log_entry)
            session.flush()

            execution_id = log_entry.execution_id

            activity.logger.info(
                "Workflow execution logged", execution_id=execution_id, status=status
            )

            return execution_id

    except Exception as e:
        activity.logger.error(
            "Failed to log workflow execution", workflow_id=workflow_id, error=str(e)
        )
        raise


@activity.defn(name="archive_report_files")
async def archive_report_files(file_paths: List[str]) -> bool:
    """
    Archive generated report files.

    Args:
        file_paths: List of file paths to archive

    Returns:
        True if archived successfully
    """
    activity.logger.info("Archiving report files", file_count=len(file_paths))

    try:
        import shutil

        archive_dir = Path(settings.storage.archive_dir)
        archive_dir.mkdir(parents=True, exist_ok=True)

        for file_path in file_paths:
            if os.path.exists(file_path):
                dest_path = archive_dir / os.path.basename(file_path)
                shutil.copy2(file_path, dest_path)
                activity.logger.info("File archived", file_path=file_path)

        return True

    except Exception as e:
        activity.logger.error("Failed to archive files", error=str(e))
        raise
