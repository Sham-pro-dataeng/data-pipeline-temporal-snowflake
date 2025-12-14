"""
Workflow execution logging utilities.
Handles logging to workflowconfig and workflowexecutionlog tables.
"""

import structlog
from datetime import datetime
from typing import Optional
from sqlalchemy import text

from database import db_manager


logger = structlog.get_logger(__name__)


def get_or_create_workflow_config(report_id: int, task_queue: str) -> int:
    """
    Get or create workflow configuration for a report.

    Args:
        report_id: Report ID
        task_queue: Temporal task queue name

    Returns:
        workflow_id (int)
    """
    with db_manager.get_session() as session:
        # Check if workflow config exists
        check_query = text("""
            SELECT workflow_id 
            FROM dbo.workflowconfig 
            WHERE report_id = :report_id
        """)
        result = session.execute(check_query, {"report_id": report_id}).fetchone()

        if result:
            workflow_id = result[0]
            logger.info(
                f"Found existing workflow config",
                workflow_id=workflow_id,
                report_id=report_id,
            )
            return workflow_id

        # Create new workflow config
        insert_query = text("""
            INSERT INTO dbo.workflowconfig 
            (report_id, task_queue, retry_policy, created_at)
            OUTPUT INSERTED.workflow_id
            VALUES 
            (:report_id, :task_queue, :retry_policy, GETDATE())
        """)

        result = session.execute(
            insert_query,
            {
                "report_id": report_id,
                "task_queue": task_queue,
                "retry_policy": "3xRetry",
            },
        )

        workflow_id = result.scalar()
        session.commit()

        logger.info(
            f"Created new workflow config", workflow_id=workflow_id, report_id=report_id
        )
        return workflow_id


def log_workflow_start(
    workflow_id: int, temporal_workflow_id: str, temporal_run_id: str
) -> int:
    """
    Log workflow execution start.

    Args:
        workflow_id: Workflow config ID from workflowconfig table
        temporal_workflow_id: Temporal workflow ID
        temporal_run_id: Temporal run ID

    Returns:
        execution_id (int)
    """
    with db_manager.get_session() as session:
        query = text("""
            INSERT INTO dbo.workflowexecutionlog 
            (workflow_id, run_status, started_at, temporal_workflow_id, temporal_run_id)
            OUTPUT INSERTED.execution_id
            VALUES 
            (:workflow_id, :run_status, GETDATE(), :temporal_workflow_id, :temporal_run_id)
        """)

        result = session.execute(
            query,
            {
                "workflow_id": workflow_id,
                "run_status": "Running",
                "temporal_workflow_id": temporal_workflow_id,
                "temporal_run_id": temporal_run_id,
            },
        )

        execution_id = result.scalar()
        session.commit()

        logger.info(
            f"Logged workflow start",
            execution_id=execution_id,
            workflow_id=workflow_id,
            temporal_workflow_id=temporal_workflow_id,
        )

        return execution_id


def log_workflow_completion(
    execution_id: int,
    status: str,
    error_message: Optional[str] = None,
    row_count: Optional[int] = None,
    files_generated: Optional[int] = None,
):
    """
    Log workflow execution completion.

    Args:
        execution_id: Execution ID from workflowexecutionlog
        status: Success or Failed
        error_message: Optional error message if failed
        row_count: Number of rows processed
        files_generated: Number of files generated
    """
    with db_manager.get_session() as session:
        query = text("""
            UPDATE dbo.workflowexecutionlog
            SET run_status = :run_status,
                error_message = :error_message,
                finished_at = GETDATE(),
                row_count = :row_count,
                files_generated = :files_generated
            WHERE execution_id = :execution_id
        """)

        session.execute(
            query,
            {
                "execution_id": execution_id,
                "run_status": status,
                "error_message": error_message,
                "row_count": row_count,
                "files_generated": files_generated,
            },
        )

        session.commit()

        logger.info(
            f"Logged workflow completion",
            execution_id=execution_id,
            status=status,
            row_count=row_count,
        )
