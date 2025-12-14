"""
Activity-level execution logging for tracking individual activity executions.
"""

import structlog
from datetime import datetime
from typing import Optional, Dict, Any
from database import db_manager
from sqlalchemy import text

logger = structlog.get_logger(__name__)


def log_activity_start(
    execution_id: Optional[int], activity_name: str, input_summary: Optional[str] = None
) -> int:
    """
    Log the start of an activity execution.

    Args:
        execution_id: Workflow execution ID (can be None for standalone activity calls)
        activity_name: Name of the activity being executed
        input_summary: Brief summary of input parameters

    Returns:
        activity_execution_id: ID of the created activity log entry
    """
    try:
        with db_manager.get_session() as session:
            # Insert and get the ID using OUTPUT clause
            query = text("""
                INSERT INTO dbo.activityexecutionlog 
                (execution_id, activity_name, activity_status, started_at, input_summary)
                OUTPUT INSERTED.activity_execution_id
                VALUES (:execution_id, :activity_name, 'Running', GETDATE(), :input_summary);
            """)

            result = session.execute(
                query,
                {
                    "execution_id": execution_id,
                    "activity_name": activity_name,
                    "input_summary": input_summary,
                },
            )

            activity_execution_id = result.scalar()
            session.commit()

            logger.info(
                "Activity started",
                activity_execution_id=activity_execution_id,
                activity_name=activity_name,
                execution_id=execution_id,
            )

            return activity_execution_id

    except Exception as e:
        logger.error(f"Failed to log activity start: {str(e)}")
        return -1  # Return invalid ID on error


def log_activity_completion(
    activity_execution_id: int,
    status: str,
    output_summary: Optional[str] = None,
    error_message: Optional[str] = None,
    retry_attempt: int = 0,
):
    """
    Log the completion of an activity execution.

    Args:
        activity_execution_id: ID from log_activity_start
        status: 'Success' or 'Failed'
        output_summary: Brief summary of output/results
        error_message: Error message if failed
        retry_attempt: Retry attempt number
    """
    if activity_execution_id <= 0:
        return  # Skip if invalid ID

    try:
        with db_manager.get_session() as session:
            query = text("""
                UPDATE dbo.activityexecutionlog
                SET activity_status = :status,
                    finished_at = GETDATE(),
                    duration_ms = DATEDIFF(MILLISECOND, started_at, GETDATE()),
                    output_summary = :output_summary,
                    error_message = :error_message,
                    retry_attempt = :retry_attempt
                WHERE activity_execution_id = :activity_execution_id;
            """)

            session.execute(
                query,
                {
                    "activity_execution_id": activity_execution_id,
                    "status": status,
                    "output_summary": output_summary,
                    "error_message": error_message,
                    "retry_attempt": retry_attempt,
                },
            )

            session.commit()

            logger.info(
                "Activity completed",
                activity_execution_id=activity_execution_id,
                status=status,
                retry_attempt=retry_attempt,
            )

    except Exception as e:
        logger.error(f"Failed to log activity completion: {str(e)}")


def get_activity_logs_for_execution(execution_id: int) -> list[Dict[str, Any]]:
    """
    Get all activity logs for a specific workflow execution.

    Args:
        execution_id: Workflow execution ID

    Returns:
        List of activity log dictionaries
    """
    try:
        with db_manager.get_session() as session:
            query = text("""
                SELECT 
                    activity_execution_id,
                    activity_name,
                    activity_status,
                    started_at,
                    finished_at,
                    duration_ms,
                    input_summary,
                    output_summary,
                    error_message,
                    retry_attempt
                FROM dbo.activityexecutionlog
                WHERE execution_id = :execution_id
                ORDER BY started_at;
            """)

            result = session.execute(query, {"execution_id": execution_id})

            activities = []
            for row in result:
                activities.append(
                    {
                        "activity_execution_id": row[0],
                        "activity_name": row[1],
                        "activity_status": row[2],
                        "started_at": row[3].isoformat() if row[3] else None,
                        "finished_at": row[4].isoformat() if row[4] else None,
                        "duration_ms": row[5],
                        "input_summary": row[6],
                        "output_summary": row[7],
                        "error_message": row[8],
                        "retry_attempt": row[9],
                    }
                )

            return activities

    except Exception as e:
        logger.error(f"Failed to get activity logs: {str(e)}")
        return []
