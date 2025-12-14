"""
FastAPI Application for triggering and monitoring report workflows.
Production-ready REST API with proper error handling.
"""

from datetime import datetime
from typing import Dict, List, Optional, Any
from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, ConfigDict
from temporalio.client import Client, WorkflowHandle
from temporalio.exceptions import WorkflowAlreadyStartedError

from config import settings
from database import get_db_session, db_manager
from models import ReportConfig, WorkflowConfig, WorkflowExecutionLog
from sqlalchemy.orm import Session
from workflows import ReportGenerationWorkflow


logger = structlog.get_logger(__name__)


# ============================================================================
# Pydantic Models
# ============================================================================


class ReportExecutionRequest(BaseModel):
    """Request model for executing a report."""

    report_id: int = Field(..., description="ID of the report to execute", gt=0)
    parameters: Optional[Dict[str, Any]] = Field(
        default=None, description="Optional runtime parameters to override defaults"
    )
    workflow_config_id: Optional[int] = Field(
        default=None, description="Optional workflow config ID for logging"
    )


class ReportExecutionResponse(BaseModel):
    """Response model for report execution."""

    success: bool
    workflow_id: str
    run_id: str
    report_id: int
    message: str
    model_config = ConfigDict(from_attributes=True)


class WorkflowStatusResponse(BaseModel):
    """Response model for workflow status."""

    workflow_id: str
    run_id: str
    status: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    model_config = ConfigDict(from_attributes=True)


class ReportListResponse(BaseModel):
    """Response model for report list."""

    report_id: int
    report_name: str
    is_active: bool
    schedule_cron: Optional[str]
    enable_email: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)


class WorkflowExecutionHistoryResponse(BaseModel):
    """Response model for workflow execution history."""

    execution_id: int
    workflow_id: int
    run_status: str
    started_at: Optional[datetime]
    finished_at: Optional[datetime]
    error_message: Optional[str]
    model_config = ConfigDict(from_attributes=True)


# ============================================================================
# Application Lifecycle
# ============================================================================


class TemporalClientManager:
    """Manages Temporal client lifecycle."""

    def __init__(self):
        self.client: Optional[Client] = None

    async def connect(self):
        """Connect to Temporal server."""
        try:
            self.client = await Client.connect(
                settings.temporal.host, namespace=settings.temporal.namespace
            )
            logger.info("Connected to Temporal server", host=settings.temporal.host)
        except Exception as e:
            logger.error("Failed to connect to Temporal", error=str(e))
            raise

    async def disconnect(self):
        """Disconnect from Temporal server."""
        if self.client:
            await self.client.close()
            logger.info("Disconnected from Temporal server")


temporal_manager = TemporalClientManager()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan events."""
    # Startup
    logger.info("Starting FastAPI application")
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ]
    )

    # Test database connection
    if not db_manager.test_connection():
        logger.error("Database connection failed")
        raise RuntimeError("Cannot connect to database")

    # Connect to Temporal
    await temporal_manager.connect()

    yield

    # Shutdown
    logger.info("Shutting down FastAPI application")
    await temporal_manager.disconnect()
    db_manager.close()


# ============================================================================
# FastAPI Application
# ============================================================================

app = FastAPI(
    title="Report Generation API",
    description="REST API for triggering and monitoring report generation workflows",
    version="1.0.0",
    lifespan=lifespan,
)


# ============================================================================
# Health Check Endpoints
# ============================================================================


@app.get("/health", tags=["Health"])
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat(),
        "service": "report-generation-api",
    }


@app.get("/health/db", tags=["Health"])
async def database_health():
    """Database health check."""
    is_healthy = db_manager.test_connection()
    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "database": "connected" if is_healthy else "disconnected",
    }


# ============================================================================
# Report Management Endpoints
# ============================================================================


@app.get("/api/v1/reports", response_model=List[ReportListResponse], tags=["Reports"])
async def list_reports(active_only: bool = True, db: Session = Depends(get_db_session)):
    """
    List all available reports.

    Args:
        active_only: If True, only return active reports
        db: Database session

    Returns:
        List of reports
    """
    try:
        query = db.query(ReportConfig)
        if active_only:
            query = query.filter(ReportConfig.is_active == True)

        reports = query.all()
        return reports

    except Exception as e:
        logger.error("Failed to list reports", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to list reports: {str(e)}",
        )


@app.get("/api/v1/reports/{report_id}", tags=["Reports"])
async def get_report_details(report_id: int, db: Session = Depends(get_db_session)):
    """
    Get detailed information about a specific report.

    Args:
        report_id: Report ID
        db: Database session

    Returns:
        Report details including parameters and configuration
    """
    try:
        report = db.query(ReportConfig).filter(ReportConfig.report_id == report_id).first()

        if not report:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Report with ID {report_id} not found",
            )

        return {
            "report_id": report.report_id,
            "report_name": report.report_name,
            "is_active": report.is_active,
            "schedule_cron": report.schedule_cron,
            "enable_email": report.enable_email,
            "enable_encryption": report.enable_encryption,
            "enable_archive": report.enable_archive,
            "enable_ftp": report.enable_ftp,
            "parameters": [
                {
                    "param_name": p.param_name,
                    "param_type": p.param_type,
                    "param_default_value": p.param_default_value,
                }
                for p in report.parameters
            ],
            "output_files": [
                {
                    "file_name": f.file_name,
                    "file_format": f.file_format,
                    "stored_procedure": f.stored_procedure,
                }
                for f in report.files
            ],
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error("Failed to get report details", report_id=report_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get report details: {str(e)}",
        )


# ============================================================================
# Workflow Execution Endpoints
# ============================================================================


@app.post("/api/v1/reports/execute", response_model=ReportExecutionResponse, tags=["Workflows"])
async def execute_report(request: ReportExecutionRequest):
    """
    Trigger a report generation workflow.

    Args:
        request: Report execution request

    Returns:
        Workflow execution details
    """
    try:
        # Generate workflow ID
        workflow_id = (
            f"{settings.temporal.workflow_id_prefix}-"
            f"{request.report_id}-"
            f"{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        )

        logger.info(
            "Starting report workflow", report_id=request.report_id, workflow_id=workflow_id
        )

        # Start workflow
        handle = await temporal_manager.client.start_workflow(
            ReportGenerationWorkflow.run,
            args=[request.report_id, request.parameters, request.workflow_config_id],
            id=workflow_id,
            task_queue=settings.temporal.task_queue,
        )

        logger.info("Workflow started successfully", workflow_id=workflow_id, run_id=handle.run_id)

        return ReportExecutionResponse(
            success=True,
            workflow_id=handle.id,
            run_id=handle.run_id,
            report_id=request.report_id,
            message="Report generation workflow started successfully",
        )

    except WorkflowAlreadyStartedError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Workflow with ID {workflow_id} is already running",
        )
    except Exception as e:
        logger.error("Failed to start workflow", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to start workflow: {str(e)}",
        )


@app.get(
    "/api/v1/workflows/{workflow_id}/status",
    response_model=WorkflowStatusResponse,
    tags=["Workflows"],
)
async def get_workflow_status(workflow_id: str):
    """
    Get the status of a running or completed workflow.

    Args:
        workflow_id: Workflow ID

    Returns:
        Workflow status and results
    """
    try:
        # Get workflow handle
        handle = temporal_manager.client.get_workflow_handle(workflow_id)

        # Check if workflow is still running
        try:
            result = await handle.result()
            return WorkflowStatusResponse(
                workflow_id=workflow_id, run_id=handle.run_id, status="completed", result=result
            )
        except Exception as e:
            # Workflow might still be running
            try:
                # Query workflow status
                status_info = await handle.query(ReportGenerationWorkflow.get_status)
                return WorkflowStatusResponse(
                    workflow_id=workflow_id,
                    run_id=handle.run_id,
                    status="running",
                    result=status_info,
                )
            except:
                # Workflow failed or doesn't exist
                return WorkflowStatusResponse(
                    workflow_id=workflow_id, run_id=handle.run_id, status="failed", error=str(e)
                )

    except Exception as e:
        logger.error("Failed to get workflow status", workflow_id=workflow_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Workflow {workflow_id} not found or error occurred: {str(e)}",
        )


@app.post("/api/v1/workflows/{workflow_id}/cancel", tags=["Workflows"])
async def cancel_workflow(workflow_id: str):
    """
    Cancel a running workflow.

    Args:
        workflow_id: Workflow ID

    Returns:
        Cancellation status
    """
    try:
        handle = temporal_manager.client.get_workflow_handle(workflow_id)
        await handle.cancel()

        logger.info("Workflow cancelled", workflow_id=workflow_id)

        return {
            "success": True,
            "workflow_id": workflow_id,
            "message": "Workflow cancellation requested",
        }

    except Exception as e:
        logger.error("Failed to cancel workflow", workflow_id=workflow_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to cancel workflow: {str(e)}",
        )


# ============================================================================
# Execution History Endpoints
# ============================================================================


@app.get(
    "/api/v1/reports/{report_id}/history",
    response_model=List[WorkflowExecutionHistoryResponse],
    tags=["History"],
)
async def get_execution_history(
    report_id: int, limit: int = 50, db: Session = Depends(get_db_session)
):
    """
    Get execution history for a report.

    Args:
        report_id: Report ID
        limit: Maximum number of records to return
        db: Database session

    Returns:
        List of execution history records
    """
    try:
        # Get workflow config for this report
        workflow_configs = (
            db.query(WorkflowConfig).filter(WorkflowConfig.report_id == report_id).all()
        )

        if not workflow_configs:
            return []

        workflow_ids = [wc.workflow_id for wc in workflow_configs]

        # Get execution logs
        logs = (
            db.query(WorkflowExecutionLog)
            .filter(WorkflowExecutionLog.workflow_id.in_(workflow_ids))
            .order_by(WorkflowExecutionLog.started_at.desc())
            .limit(limit)
            .all()
        )

        return logs

    except Exception as e:
        logger.error("Failed to get execution history", report_id=report_id, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to get execution history: {str(e)}",
        )


# ============================================================================
# Entry Point
# ============================================================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "api:app",
        host=settings.api.host,
        port=settings.api.port,
        workers=settings.api.workers,
        reload=settings.api.reload,
    )
