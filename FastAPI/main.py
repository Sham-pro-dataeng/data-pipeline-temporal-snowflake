"""
FastAPI application for managing report configurations and triggering workflows.
Simple REST API to update reportconfig table settings and run reports.
"""

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional, Dict, Any
import sqlalchemy
from sqlalchemy import text
import asyncio
from temporalio.client import Client

app = FastAPI(title="Report Config API", version="1.0.0")

# Temporal connection settings
TEMPORAL_HOST = "localhost:7233"
TEMPORAL_NAMESPACE = "default"
TEMPORAL_TASK_QUEUE = "report-test-queue"

# Database connection settings
DB_SERVER = "AAM-SQL01-DEV"
DB_NAME = "IDH"
DB_DRIVER = "ODBC Driver 17 for SQL Server"


def get_db_engine():
    """Create database engine with Windows Authentication."""
    connection_string = (
        f"DRIVER={{{DB_DRIVER}}};"
        f"SERVER={DB_SERVER};"
        f"DATABASE={DB_NAME};"
        f"Trusted_Connection=yes;"
        f"Encrypt=yes;"
        f"TrustServerCertificate=yes"
    )

    from urllib.parse import quote_plus

    connection_url = f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"

    return sqlalchemy.create_engine(connection_url)


class ReportConfigUpdate(BaseModel):
    """Model for updating report configuration."""

    is_active: Optional[bool] = None
    enable_email: Optional[bool] = None
    enable_encryption: Optional[bool] = None
    enable_archive: Optional[bool] = None
    enable_ftp: Optional[bool] = None


class ReportConfigResponse(BaseModel):
    """Model for report configuration response."""

    report_id: int
    report_name: str
    is_active: bool
    enable_email: bool
    enable_encryption: bool
    enable_archive: bool
    enable_ftp: bool


class RunReportRequest(BaseModel):
    """Model for running a report."""

    report_id: int
    parameters: Optional[Dict[str, Any]] = None
    force_encryption: Optional[bool] = None
    force_archive: Optional[bool] = None
    force_email: Optional[bool] = None


class RunReportResponse(BaseModel):
    """Model for report execution response."""

    success: bool
    message: str
    workflow_id: str
    run_id: str
    result: Optional[Dict[str, Any]] = None


class FilePathsRequest(BaseModel):
    """Model for operations requiring file paths."""

    file_paths: list[str] = []


class EncryptFilesRequest(BaseModel):
    """Model for encryption request."""

    file_paths: list[str] = []
    password: Optional[str] = None


@app.get("/")
def root():
    """Root endpoint."""
    return {
        "message": "Report Config API",
        "version": "1.0.0",
        "endpoints": [
            "GET /reports - List all reports",
            "GET /reports/{report_id} - Get report config",
            "PUT /reports/{report_id} - Update report config",
            "POST /reports/{report_id}/run - Run full report workflow",
            "POST /reports/{report_id}/query - Execute query only (no files)",
            "POST /reports/{report_id}/generate-csv - Generate CSV files only",
            "POST /reports/{report_id}/encrypt - Encrypt specific files",
            "POST /reports/{report_id}/archive - Archive specific files",
            "POST /reports/{report_id}/send-email - Send email with attachments",
        ],
    }


@app.get("/reports", response_model=list[ReportConfigResponse])
def list_reports():
    """Get all report configurations."""
    engine = get_db_engine()

    try:
        with engine.connect() as conn:
            query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig
                ORDER BY report_id
            """)

            result = conn.execute(query)
            reports = []

            for row in result:
                reports.append(
                    {
                        "report_id": row[0],
                        "report_name": row[1],
                        "is_active": bool(row[2]),
                        "enable_email": bool(row[3]),
                        "enable_encryption": bool(row[4]),
                        "enable_archive": bool(row[5]),
                        "enable_ftp": bool(row[6]),
                    }
                )

            return reports

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        engine.dispose()


@app.get("/reports/{report_id}", response_model=ReportConfigResponse)
def get_report(report_id: int):
    """Get configuration for a specific report."""
    engine = get_db_engine()

    try:
        with engine.connect() as conn:
            query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig
                WHERE report_id = :report_id
            """)

            result = conn.execute(query, {"report_id": report_id}).fetchone()

            if not result:
                raise HTTPException(
                    status_code=404, detail=f"Report {report_id} not found"
                )

            return {
                "report_id": result[0],
                "report_name": result[1],
                "is_active": bool(result[2]),
                "enable_email": bool(result[3]),
                "enable_encryption": bool(result[4]),
                "enable_archive": bool(result[5]),
                "enable_ftp": bool(result[6]),
            }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        engine.dispose()


@app.put("/reports/{report_id}", response_model=ReportConfigResponse)
def update_report(report_id: int, config: ReportConfigUpdate):
    """Update report configuration flags."""
    engine = get_db_engine()

    try:
        with engine.connect() as conn:
            # Build dynamic UPDATE statement for provided fields only
            updates = []
            params = {"report_id": report_id}

            if config.is_active is not None:
                updates.append("is_active = :is_active")
                params["is_active"] = 1 if config.is_active else 0

            if config.enable_email is not None:
                updates.append("enable_email = :enable_email")
                params["enable_email"] = 1 if config.enable_email else 0

            if config.enable_encryption is not None:
                updates.append("enable_encryption = :enable_encryption")
                params["enable_encryption"] = 1 if config.enable_encryption else 0

            if config.enable_archive is not None:
                updates.append("enable_archive = :enable_archive")
                params["enable_archive"] = 1 if config.enable_archive else 0

            if config.enable_ftp is not None:
                updates.append("enable_ftp = :enable_ftp")
                params["enable_ftp"] = 1 if config.enable_ftp else 0

            if not updates:
                raise HTTPException(status_code=400, detail="No fields to update")

            # Execute UPDATE
            update_query = text(f"""
                UPDATE dbo.reportconfig
                SET {', '.join(updates)}
                WHERE report_id = :report_id
            """)

            conn.execute(update_query, params)
            conn.commit()

            # Fetch updated record
            select_query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig
                WHERE report_id = :report_id
            """)

            result = conn.execute(select_query, {"report_id": report_id}).fetchone()

            if not result:
                raise HTTPException(
                    status_code=404, detail=f"Report {report_id} not found"
                )

            return {
                "report_id": result[0],
                "report_name": result[1],
                "is_active": bool(result[2]),
                "enable_email": bool(result[3]),
                "enable_encryption": bool(result[4]),
                "enable_archive": bool(result[5]),
                "enable_ftp": bool(result[6]),
            }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    finally:
        engine.dispose()


@app.post("/reports/{report_id}/run", response_model=RunReportResponse)
async def run_report(report_id: int):
    """Trigger a full report workflow."""
    try:
        client = await Client.connect(TEMPORAL_HOST, namespace=TEMPORAL_NAMESPACE)
        workflow_id = f"api-report-{report_id}-{int(asyncio.get_event_loop().time())}"

        handle = await client.start_workflow(
            "GenerateCSVReportWorkflow",
            args=[report_id],
            id=workflow_id,
            task_queue=TEMPORAL_TASK_QUEUE,
        )

        result = await handle.result()

        return {
            "success": True,
            "message": "Report generated successfully",
            "workflow_id": workflow_id,
            "run_id": handle.result_run_id,
            "result": result,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Workflow failed: {str(e)}")


@app.post("/reports/{report_id}/query")
async def execute_query_only(report_id: int):
    """Execute report query and return results (no file generation)."""
    try:
        client = await Client.connect(TEMPORAL_HOST, namespace=TEMPORAL_NAMESPACE)

        # Import activities
        import sys

        sys.path.insert(0, "../TestRun")
        from activities import fetch_report_config, execute_report_query

        # Fetch config (execution_id=None for standalone calls)
        report_config = await fetch_report_config(report_id, execution_id=None)

        # Execute query (execution_id=None for standalone calls)
        query_result = await execute_report_query(
            report_config, None, execution_id=None
        )

        return {
            "success": True,
            "message": "Query executed successfully",
            "report_name": report_config.report_name,
            "row_count": query_result.row_count,
            "columns": query_result.columns,
            "execution_time": query_result.execution_time,
            "sample_data": query_result.data[:10] if query_result.data else [],
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Query execution failed: {str(e)}")


@app.post("/reports/{report_id}/generate-csv")
async def generate_csv_only(report_id: int):
    """Execute query and generate CSV files (no email/encryption/archive)."""
    try:
        import sys

        sys.path.insert(0, "../TestRun")
        from activities import (
            fetch_report_config,
            execute_report_query,
            generate_csv_file,
        )

        # Fetch config (execution_id=None for standalone calls)
        report_config = await fetch_report_config(report_id, execution_id=None)

        # Execute query (execution_id=None for standalone calls)
        query_result = await execute_report_query(
            report_config, None, execution_id=None
        )

        # Generate CSV (execution_id=None for standalone calls)
        file_paths = await generate_csv_file(
            report_config, query_result, execution_id=None
        )

        return {
            "success": True,
            "message": "CSV files generated successfully",
            "report_name": report_config.report_name,
            "row_count": query_result.row_count,
            "files_generated": file_paths,
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"CSV generation failed: {str(e)}")


@app.post("/reports/{report_id}/encrypt")
async def encrypt_files_only(report_id: int, request: EncryptFilesRequest):
    """Encrypt specific files independently."""
    try:
        import sys

        sys.path.insert(0, "../TestRun")
        from activities import fetch_report_config, encrypt_files

        engine = get_db_engine()
        with engine.connect() as conn:
            query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig 
                WHERE report_id = :report_id
            """)
            result = conn.execute(query, {"report_id": report_id}).fetchone()
            if not result:
                raise HTTPException(
                    status_code=404, detail=f"Report {report_id} not found"
                )

            report_config = {
                "report_id": result[0],
                "report_name": result[1],
                "is_active": bool(result[2]),
                "email_enabled": bool(result[3]),
                "encryption_enabled": True,  # Force encryption
                "archive_enabled": bool(result[5]),
                "ftp_enabled": bool(result[6]),
            }
        engine.dispose()

        # Get file paths - default to all files in output folder
        from pathlib import Path

        if not request.file_paths:
            output_dir = Path("../TestRun/output")
            if output_dir.exists():
                request.file_paths = [
                    str(f) for f in output_dir.glob("*") if f.is_file()
                ]
            else:
                request.file_paths = []

        if not request.file_paths:
            raise HTTPException(
                status_code=404,
                detail="No files found in output folder. Specify file_paths or generate files first.",
            )

        # Verify files exist
        missing_files = [f for f in request.file_paths if not Path(f).exists()]
        if missing_files:
            raise HTTPException(
                status_code=404, detail=f"Files not found: {', '.join(missing_files)}"
            )

        # Encrypt files (execution_id=None for standalone calls)
        encrypted_files = await encrypt_files(
            report_config, request.file_paths, request.password, execution_id=None
        )

        return {
            "success": True,
            "message": f"Encrypted {len(encrypted_files)} files",
            "report_name": report_config["report_name"],
            "encrypted_files": encrypted_files,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Encryption failed: {str(e)}")


@app.post("/reports/{report_id}/archive")
async def archive_files_only(report_id: int, request: FilePathsRequest = None):
    """Archive specific files independently (moves from output to archive).

    Body (optional):
    {
        "file_paths": ["path1", "path2"]  // Optional, defaults to all files in output folder
    }

    Or send empty body {} to archive all files from output folder.
    """
    try:
        import sys
        import os
        from pathlib import Path as PathLib

        # Change to TestRun directory so relative paths work correctly
        script_dir = PathLib(__file__).parent
        testrun_dir = (script_dir / "../TestRun").resolve()
        os.chdir(testrun_dir)

        sys.path.insert(0, str(testrun_dir))
        from activities import archive_files

        engine = get_db_engine()
        with engine.connect() as conn:
            query = text("""
                SELECT report_id, report_name, is_active, enable_email, 
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig 
                WHERE report_id = :report_id
            """)
            result = conn.execute(query, {"report_id": report_id}).fetchone()
            if not result:
                raise HTTPException(
                    status_code=404, detail=f"Report {report_id} not found"
                )

            report_config = {
                "report_id": result[0],
                "report_name": result[1],
                "is_active": bool(result[2]),
                "email_enabled": bool(result[3]),
                "encryption_enabled": bool(result[4]),
                "archive_enabled": True,  # Force archive
                "ftp_enabled": bool(result[6]),
            }
        engine.dispose()

        # Get file paths - default to all files in output folder
        from pathlib import Path

        file_paths = []
        if request and request.file_paths:
            file_paths = request.file_paths
        else:
            # Default: get all files from TestRun/output folder
            # Get absolute path relative to this script
            script_dir = Path(__file__).parent
            output_dir = (script_dir / "../TestRun/output").resolve()
            if output_dir.exists():
                file_paths = [
                    str(f.absolute()) for f in output_dir.glob("*") if f.is_file()
                ]

        if not file_paths:
            raise HTTPException(
                status_code=404,
                detail="No files found in output folder. Generate files first or specify file_paths.",
            )

        # Verify files exist
        missing_files = [f for f in file_paths if not Path(f).exists()]
        if missing_files:
            raise HTTPException(
                status_code=404, detail=f"Files not found: {', '.join(missing_files)}"
            )

        # Archive files (execution_id=None for standalone calls)
        success = await archive_files(report_config, file_paths, execution_id=None)

        return {
            "success": success,
            "message": f"Archived {len(file_paths)} files"
            if success
            else "Archive failed",
            "report_name": report_config["report_name"],
            "file_count": len(file_paths),
            "files": file_paths,
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Archive failed: {str(e)}")


@app.post("/reports/{report_id}/send-email")
async def send_email_only(report_id: int, request: FilePathsRequest):
    """Send email with attachments independently."""
    try:
        import sys

        sys.path.insert(0, "../TestRun")
        from activities import fetch_report_config, send_report_email

        # Fetch full report config (includes email settings, execution_id=None for standalone calls)
        report_config = await fetch_report_config(report_id, execution_id=None)

        # Get file paths - default to most recent file in output folder
        from pathlib import Path

        if not request.file_paths:
            output_dir = Path("../TestRun/output")
            if output_dir.exists():
                files = sorted(
                    output_dir.glob("*"), key=lambda f: f.stat().st_mtime, reverse=True
                )
                files = [f for f in files if f.is_file()]
                if files:
                    request.file_paths = [str(files[0])]  # Most recent file
                else:
                    request.file_paths = []
            else:
                request.file_paths = []

        if not request.file_paths:
            raise HTTPException(
                status_code=404,
                detail="No files found in output folder. Specify file_paths or generate files first.",
            )

        # Verify files exist
        missing_files = [f for f in request.file_paths if not Path(f).exists()]
        if missing_files:
            raise HTTPException(
                status_code=404, detail=f"Files not found: {', '.join(missing_files)}"
            )

        if not report_config.email_settings or not report_config.recipients:
            raise HTTPException(
                status_code=400,
                detail="Email settings or recipients not configured for this report",
            )

        # Force enable email for this call
        report_config.email_enabled = True

        # Send email (execution_id=None for standalone calls)
        success = await send_report_email(
            report_config, request.file_paths, execution_id=None
        )

        return {
            "success": success,
            "message": "Email sent successfully" if success else "Email sending failed",
            "report_name": report_config.report_name,
            "recipient_count": len(report_config.recipients),
            "files_attached": len(request.file_paths),
        }
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Email sending failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
