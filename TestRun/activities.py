"""
Temporal Activities for CSV Report Generation.
Each activity is a unit of work that can be retried independently.
"""

import structlog
import pandas as pd
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any

from temporalio import activity

from config import settings
from database import db_manager, execute_stored_procedure
from models import ReportConfig, QueryResult
from activity_logging import log_activity_start, log_activity_completion


logger = structlog.get_logger(__name__)


@activity.defn(name="fetch_report_config")
async def fetch_report_config(report_id: int, execution_id: int = None) -> ReportConfig:
    """
    Fetch report configuration from database.

    Args:
        report_id: ID of the report to fetch
        execution_id: Optional workflow execution ID for logging

    Returns:
        ReportConfig object with configuration details
    """
    activity.logger.info(f"Fetching report config for report_id={report_id}")

    activity_log_id = log_activity_start(
        execution_id, "fetch_report_config", f"report_id={report_id}"
    )

    try:
        with db_manager.get_session() as session:
            # Query report configuration
            from sqlalchemy import text

            # Get main report config
            report_query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig 
                WHERE report_id = :report_id
            """)
            report = session.execute(report_query, {"report_id": report_id}).fetchone()

            if not report:
                raise ValueError(f"Report with ID {report_id} not found")

            if not report[2]:  # is_active
                raise ValueError(f"Report {report[1]} is not active")

            # Get parameters
            params_query = text("""
                SELECT param_name, param_type, param_default_value
                FROM dbo.reportparameters
                WHERE report_id = :report_id
            """)
            params_result = session.execute(
                params_query, {"report_id": report_id}
            ).fetchall()

            parameters = {}
            for param in params_result:
                param_name, param_type, default_value = param
                # Convert "NULL" string to None and handle type conversion
                if default_value == "NULL" or default_value is None:
                    parameters[param_name] = None
                elif param_type == "INT":
                    parameters[param_name] = int(default_value)
                elif param_type == "FLOAT" or param_type == "DECIMAL":
                    parameters[param_name] = float(default_value)
                elif param_type == "DATE" or param_type == "DATETIME":
                    # Keep as string for SQL execution
                    parameters[param_name] = default_value
                else:
                    # String or other types
                    parameters[param_name] = default_value

            # Get file configurations
            files_query = text("""
                SELECT file_name, file_format, stored_procedure
                FROM dbo.reportfiles
                WHERE report_id = :report_id
            """)
            files_result = session.execute(
                files_query, {"report_id": report_id}
            ).fetchall()

            output_files = []
            stored_procedure = None
            for file_row in files_result:
                file_name, file_format, sp = file_row
                output_files.append(
                    {
                        "file_name": file_name,
                        "file_format": file_format,
                        "stored_procedure": sp,
                    }
                )
                if sp and not stored_procedure:
                    stored_procedure = sp

            if not stored_procedure:
                raise ValueError(f"No stored procedure defined for report {report_id}")

            # Get email settings if email is enabled
            email_settings = None
            recipients = None

            if report[3]:  # enable_email
                activity.logger.info(
                    f"Email enabled for report {report_id}, fetching settings"
                )

                email_query = text("""
                    SELECT sender, subject, body
                    FROM dbo.reportemailsettings
                    WHERE report_id = :report_id
                """)
                email_result = session.execute(
                    email_query, {"report_id": report_id}
                ).fetchone()

                if email_result:
                    email_settings = {
                        "sender": email_result[0],
                        "subject": email_result[1],
                        "body": email_result[2],
                    }
                    activity.logger.info(
                        f"Email settings found: {email_settings['sender']}"
                    )
                else:
                    activity.logger.warning(
                        f"No email settings found for report {report_id}"
                    )

                # Get recipients
                recipients_query = text("""
                    SELECT email, type
                    FROM dbo.reportrecipients
                    WHERE report_id = :report_id
                """)
                recipients_result = session.execute(
                    recipients_query, {"report_id": report_id}
                ).fetchall()

                recipients = [{"email": r[0], "type": r[1]} for r in recipients_result]
                activity.logger.info(f"Found {len(recipients)} recipients")

            report_config = ReportConfig(
                report_id=report[0],
                report_name=report[1],
                stored_procedure=stored_procedure,
                parameters=parameters,
                output_files=output_files,
                email_enabled=report[3],
                encryption_enabled=report[4],
                archive_enabled=report[5],
                ftp_enabled=report[6],
                email_settings=email_settings,
                recipients=recipients,
            )

            activity.logger.info(
                f"Report config fetched successfully",
                report_name=report_config.report_name,
                procedure=stored_procedure,
            )

            log_activity_completion(
                activity_log_id, "Success", f"report_name={report_config.report_name}"
            )

            return report_config

    except Exception as e:
        activity.logger.error(f"Failed to fetch report config: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        raise


def _dataframe_to_serializable_dict(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Convert pandas DataFrame to list of dicts with JSON-serializable values.
    Pandas handles datetime/date conversion automatically with to_dict.
    """
    # Convert to dict with 'records' orientation, which creates list of dicts
    # date_format='iso' ensures dates are converted to ISO strings
    return df.to_dict("records")


@activity.defn(name="execute_report_query")
async def execute_report_query(
    report_config: ReportConfig,
    runtime_parameters: Dict[str, Any] = None,
    execution_id: int = None,
) -> QueryResult:
    """
    Execute stored procedure to get report data.

    Args:
        report_config: Report configuration
        runtime_parameters: Optional runtime parameters to override defaults
        execution_id: Optional workflow execution ID for logging

    Returns:
        QueryResult with data and metadata
    """
    activity.logger.info(
        f"Executing report query", procedure=report_config.stored_procedure
    )

    activity_log_id = log_activity_start(
        execution_id,
        "execute_report_query",
        f"procedure={report_config.stored_procedure}",
    )

    try:
        # Merge parameters
        params = report_config.parameters.copy()
        if runtime_parameters:
            params.update(runtime_parameters)

        # Log the final parameters being used
        activity.logger.info(
            "Final parameters for stored procedure",
            procedure=report_config.stored_procedure,
            parameters=params,
            from_config=report_config.parameters,
            from_runtime=runtime_parameters or {},
        )

        with db_manager.get_session() as session:
            # Execute stored procedure
            results = execute_stored_procedure(
                session, report_config.stored_procedure, params
            )

            # Convert to pandas DataFrame for easier data handling
            df = pd.DataFrame(results)

            # Convert all columns to string to ensure JSON serialization
            # This handles datetime, date, Decimal, and other non-JSON types
            if not df.empty:
                # Convert each column to string explicitly
                for col in df.columns:
                    df[col] = df[col].apply(lambda x: str(x) if x is not None else None)

                serialized_results = df.to_dict("records")
                columns = df.columns.tolist()
            else:
                serialized_results = []
                columns = []

            query_result = QueryResult(
                data=serialized_results,
                row_count=len(df),
                columns=columns,
                execution_time=datetime.utcnow().isoformat(),
            )

            activity.logger.info(
                f"Query executed successfully", rows_returned=query_result.row_count
            )

            log_activity_completion(
                activity_log_id, "Success", f"rows={query_result.row_count}"
            )

            return query_result

    except Exception as e:
        activity.logger.error(f"Failed to execute query: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        raise


@activity.defn(name="generate_csv_file")
async def generate_csv_file(
    report_config: ReportConfig, query_result: QueryResult, execution_id: int = None
) -> List[str]:
    """
    Generate CSV file(s) from query results.

    Args:
        report_config: Report configuration
        query_result: Query execution results
        execution_id: Optional workflow execution ID for logging

    Returns:
        List of generated file paths
    """
    activity.logger.info(
        f"Generating CSV files", file_count=len(report_config.output_files)
    )

    activity_log_id = log_activity_start(
        execution_id,
        "generate_csv_file",
        f"rows={query_result.row_count}, files={len(report_config.output_files)}",
    )

    try:
        # Ensure output directory exists
        output_dir = Path(settings.storage.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Convert query result data back to DataFrame for CSV generation
        df = pd.DataFrame(query_result.data)

        generated_files = []

        # Generate each requested CSV file
        for file_config in report_config.output_files:
            if file_config["file_format"] != "CSV":
                activity.logger.info(
                    f"Skipping non-CSV format: {file_config['file_format']}"
                )
                continue

            # Create timestamped filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            base_name = file_config["file_name"].replace(".csv", "")
            file_name = f"{base_name}_{timestamp}.csv"
            file_path = output_dir / file_name

            # Write CSV using pandas - much simpler and handles all data types
            df.to_csv(
                file_path, index=False, encoding="utf-8-sig", date_format="%Y-%m-%d"
            )

            activity.logger.info(
                f"CSV file generated",
                file_path=str(file_path),
                rows=query_result.row_count,
            )

            generated_files.append(str(file_path))

        activity.logger.info(
            f"All CSV files generated", files_count=len(generated_files)
        )

        log_activity_completion(
            activity_log_id, "Success", f"files_generated={len(generated_files)}"
        )

        return generated_files

    except Exception as e:
        activity.logger.error(f"Failed to generate CSV files: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        raise


@activity.defn(name="send_report_email")
async def send_report_email(
    report_config: ReportConfig, file_paths: List[str], execution_id: int = None
) -> bool:
    """
    Send report via email with CSV attachments.

    Args:
        report_config: Report configuration with email settings
        file_paths: List of file paths to attach
        execution_id: Optional workflow execution ID for logging

    Returns:
        True if email sent successfully
    """
    activity.logger.info(
        f"Sending report email",
        report_name=report_config.report_name,
        recipient_count=len(report_config.recipients or []),
    )

    activity_log_id = log_activity_start(
        execution_id,
        "send_report_email",
        f"recipients={len(report_config.recipients or [])}, files={len(file_paths)}",
    )

    if not report_config.email_enabled or not report_config.recipients:
        activity.logger.info("Email not enabled or no recipients configured")
        log_activity_completion(
            activity_log_id, "Success", "Email skipped - not enabled"
        )
        return False

    try:
        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText
        from email.mime.base import MIMEBase
        from email import encoders
        import socket

        # Prepare email message
        msg = MIMEMultipart()
        msg["From"] = report_config.email_settings["sender"]
        msg["Subject"] = report_config.email_settings["subject"]

        # Separate recipients by type
        to_recipients = [
            r["email"] for r in report_config.recipients if r["type"] == "To"
        ]
        cc_recipients = [
            r["email"] for r in report_config.recipients if r["type"] == "Cc"
        ]
        bcc_recipients = [
            r["email"] for r in report_config.recipients if r["type"] == "Bcc"
        ]

        msg["To"] = ", ".join(to_recipients)
        if cc_recipients:
            msg["Cc"] = ", ".join(cc_recipients)

        # Add email body
        body = report_config.email_settings["body"]
        msg.attach(MIMEText(body, "plain"))

        # Attach CSV files
        for file_path in file_paths:
            if Path(file_path).exists():
                with open(file_path, "rb") as f:
                    part = MIMEBase("application", "octet-stream")
                    part.set_payload(f.read())
                    encoders.encode_base64(part)
                    part.add_header(
                        "Content-Disposition",
                        f"attachment; filename= {Path(file_path).name}",
                    )
                    msg.attach(part)

        # Send email using SMTP
        all_recipients = to_recipients + cc_recipients + bcc_recipients

        try:
            # Connect to SMTP server (matching working code pattern)
            activity.logger.info(f"Connecting to SMTP server: {settings.email.host}")
            s = smtplib.SMTP("mail.apollolp.com")
            s.send_message(msg)
            s.quit()

            activity.logger.info(
                "Email sent successfully",
                report_name=report_config.report_name,
                recipient_count=len(all_recipients),
            )

            log_activity_completion(
                activity_log_id,
                "Success",
                f"recipients={len(all_recipients)}, files={len(file_paths)}",
            )

            return True

        except (
            socket.error,
            ConnectionRefusedError,
            TimeoutError,
            OSError,
        ) as smtp_error:
            activity.logger.warning(
                f"SMTP connection failed: {str(smtp_error)}. "
                f"Email not sent but report generated successfully. "
                f"Check SMTP settings: mail.apollolp.com"
            )
            log_activity_completion(
                activity_log_id, "Failed", error_message=f"SMTP: {str(smtp_error)}"
            )
            # Don't raise - allow workflow to complete successfully
            return False

    except Exception as e:
        activity.logger.error(f"Failed to prepare email: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        # Don't raise - allow workflow to complete successfully
        return False


@activity.defn(name="encrypt_files")
async def encrypt_files(
    report_config: ReportConfig,
    file_paths: List[str],
    encryption_password: str = None,
    execution_id: int = None,
) -> List[str]:
    """
    Encrypt generated files using AES-256 encryption.

    Args:
        report_config: Report configuration (can be dict or ReportConfig object)
        file_paths: List of file paths to encrypt
        encryption_password: Optional password override (uses config if not provided)
        execution_id: Optional workflow execution ID for logging

    Returns:
        List of encrypted file paths
    """
    # Handle dict input (Temporal serializes objects to dict)
    if isinstance(report_config, dict):
        report_name = report_config.get("report_name", "Unknown")
        encryption_enabled = report_config.get("encryption_enabled", False)
    else:
        report_name = report_config.report_name
        encryption_enabled = report_config.encryption_enabled

    activity.logger.info(
        "Encrypting files",
        report_name=report_name,
        file_count=len(file_paths),
    )

    activity_log_id = log_activity_start(
        execution_id,
        "encrypt_files",
        f"files={len(file_paths)}, enabled={encryption_enabled}",
    )

    if not encryption_enabled:
        activity.logger.info("Encryption not enabled for this report")
        log_activity_completion(
            activity_log_id, "Success", "Encryption skipped - not enabled"
        )
        return file_paths

    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
        from cryptography.hazmat.backends import default_backend
        from cryptography.fernet import Fernet
        import base64
        import os

        # Get encryption password
        password = encryption_password or settings.encryption.password
        if not password:
            activity.logger.warning(
                "Encryption enabled but no password configured. Skipping encryption."
            )
            return file_paths

        encrypted_files = []

        for file_path in file_paths:
            if not Path(file_path).exists():
                activity.logger.warning(f"File not found, skipping: {file_path}")
                continue

            try:
                # Generate a random salt for each file
                salt = os.urandom(16)

                # Derive encryption key from password using PBKDF2
                kdf = PBKDF2HMAC(
                    algorithm=hashes.SHA256(),
                    length=32,
                    salt=salt,
                    iterations=100000,
                    backend=default_backend(),
                )
                key = base64.urlsafe_b64encode(kdf.derive(password.encode()))

                # Create Fernet cipher
                cipher = Fernet(key)

                # Read original file
                with open(file_path, "rb") as f:
                    file_data = f.read()

                # Encrypt file data
                encrypted_data = cipher.encrypt(file_data)

                # Create encrypted file path
                encrypted_path = str(Path(file_path).with_suffix(".encrypted"))

                # Write encrypted file (salt + encrypted data)
                with open(encrypted_path, "wb") as f:
                    f.write(salt)  # Write salt first (16 bytes)
                    f.write(encrypted_data)  # Then encrypted data

                # Remove original file after successful encryption
                Path(file_path).unlink()

                activity.logger.info(
                    f"File encrypted successfully",
                    original=file_path,
                    encrypted=encrypted_path,
                )

                encrypted_files.append(encrypted_path)

            except Exception as file_error:
                activity.logger.error(
                    f"Failed to encrypt file {file_path}: {str(file_error)}"
                )
                # Keep original file in the list if encryption fails
                encrypted_files.append(file_path)

        activity.logger.info(
            f"Encryption completed",
            total_files=len(file_paths),
            encrypted_count=len(
                [f for f in encrypted_files if f.endswith(".encrypted")]
            ),
        )

        encrypted_count = len([f for f in encrypted_files if f.endswith(".encrypted")])
        log_activity_completion(
            activity_log_id, "Success", f"encrypted={encrypted_count}/{len(file_paths)}"
        )

        return encrypted_files

    except Exception as e:
        activity.logger.error(f"Encryption process failed: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        # Return original files if encryption fails
        return file_paths


@activity.defn(name="archive_files")
async def archive_files(
    report_config: ReportConfig, file_paths: List[str], execution_id: int = None
) -> bool:
    """
    Archive generated files by copying them to the archive directory.

    Args:
        report_config: Report configuration (can be dict or ReportConfig object)
        file_paths: List of file paths to archive
        execution_id: Optional workflow execution ID for logging

    Returns:
        True if archiving was successful
    """
    # Handle dict input (Temporal serializes objects to dict)
    if isinstance(report_config, dict):
        report_name = report_config.get("report_name", "Unknown")
        archive_enabled = report_config.get("archive_enabled", False)
    else:
        report_name = report_config.report_name
        archive_enabled = report_config.archive_enabled

    activity.logger.info(
        "Archiving files", report_name=report_name, file_count=len(file_paths)
    )

    activity_log_id = log_activity_start(
        execution_id,
        "archive_files",
        f"files={len(file_paths)}, enabled={archive_enabled}",
    )

    if not archive_enabled:
        activity.logger.info("Archiving not enabled for this report")
        log_activity_completion(
            activity_log_id, "Success", "Archiving skipped - not enabled"
        )
        return False

    try:
        import shutil

        # Ensure archive directory exists
        archive_dir = Path(settings.storage.archive_dir)
        archive_dir.mkdir(parents=True, exist_ok=True)

        archived_count = 0

        for file_path in file_paths:
            file_path_obj = Path(file_path)
            if not file_path_obj.exists():
                activity.logger.warning(f"File not found, skipping: {file_path}")
                continue

            try:
                # Move file to archive directory (preserving the timestamped filename)
                dest_path = archive_dir / file_path_obj.name
                shutil.move(str(file_path_obj), str(dest_path))

                activity.logger.info(
                    "File archived and removed from output",
                    source=file_path,
                    destination=str(dest_path),
                )

                archived_count += 1

            except Exception as file_error:
                activity.logger.error(
                    f"Failed to archive file {file_path}: {str(file_error)}"
                )

        activity.logger.info(
            "Archiving completed",
            total_files=len(file_paths),
            archived_count=archived_count,
            archive_location=str(archive_dir),
        )

        log_activity_completion(
            activity_log_id, "Success", f"archived={archived_count}/{len(file_paths)}"
        )

        return archived_count > 0

    except Exception as e:
        activity.logger.error(f"Archiving process failed: {str(e)}")
        log_activity_completion(activity_log_id, "Failed", error_message=str(e))
        return False
