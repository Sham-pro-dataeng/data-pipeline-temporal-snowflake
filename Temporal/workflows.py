"""
Temporal Workflow for Report Generation.
Orchestrates the entire report generation process with fault tolerance.
"""

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from dataclasses import asdict

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ApplicationError

with workflow.unsafe.imports_passed_through():
    from activities import (
        fetch_report_config,
        execute_report_query,
        generate_report_files,
        send_report_email,
        log_workflow_execution,
        archive_report_files,
        ReportData,
    )


@workflow.defn(name="ReportGenerationWorkflow")
class ReportGenerationWorkflow:
    """
    Main workflow for generating and distributing reports.

    This workflow orchestrates:
    1. Fetching report configuration
    2. Executing queries to get data
    3. Generating output files
    4. Sending emails (if enabled)
    5. Archiving files (if enabled)
    6. Logging execution

    Features:
    - Automatic retries with exponential backoff
    - Comprehensive error handling
    - Execution logging
    - Configurable timeouts
    """

    def __init__(self) -> None:
        self._report_data: Optional[ReportData] = None
        self._execution_id: Optional[int] = None
        self._generated_files: List[str] = []
        self._start_time: datetime = datetime.utcnow()

    @workflow.run
    async def run(
        self,
        report_id: int,
        runtime_parameters: Optional[Dict[str, Any]] = None,
        workflow_config_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Execute the report generation workflow.

        Args:
            report_id: ID of the report to generate
            runtime_parameters: Optional parameters to override defaults
            workflow_config_id: Optional workflow config ID for logging

        Returns:
            Dictionary with execution results
        """
        workflow.logger.info(
            "Starting report generation workflow",
            report_id=report_id,
            workflow_id=workflow.info().workflow_id,
        )

        self._start_time = datetime.utcnow()

        try:
            # Step 1: Fetch report configuration
            self._report_data = await self._fetch_config(report_id)

            # Step 2: Log workflow start
            if workflow_config_id:
                self._execution_id = await self._log_execution_start(workflow_config_id)

            # Step 3: Execute report query
            query_result = await self._execute_query(runtime_parameters)

            # Step 4: Generate report files
            self._generated_files = await self._generate_files(query_result)

            # Step 5: Send email if enabled
            email_sent = False
            if self._report_data.email_enabled:
                email_sent = await self._send_email()

            # Step 6: Archive files if enabled
            archived = False
            if self._report_data.archive_enabled:
                archived = await self._archive_files()

            # Step 7: Log successful execution
            if workflow_config_id:
                await self._log_execution_complete(workflow_config_id, "Success")

            result = {
                "success": True,
                "report_id": report_id,
                "report_name": self._report_data.report_name,
                "execution_id": self._execution_id,
                "generated_files": self._generated_files,
                "row_count": query_result.get("row_count", 0),
                "email_sent": email_sent,
                "archived": archived,
                "execution_time_seconds": (datetime.utcnow() - self._start_time).total_seconds(),
            }

            workflow.logger.info(
                "Report generation workflow completed successfully",
                report_id=report_id,
                files_generated=len(self._generated_files),
            )

            return result

        except Exception as e:
            workflow.logger.error(
                "Report generation workflow failed", report_id=report_id, error=str(e)
            )

            # Log failure
            if workflow_config_id:
                await self._log_execution_complete(
                    workflow_config_id, "Failed", error_message=str(e)
                )

            return {
                "success": False,
                "report_id": report_id,
                "error": str(e),
                "execution_id": self._execution_id,
                "execution_time_seconds": (datetime.utcnow() - self._start_time).total_seconds(),
            }

    async def _fetch_config(self, report_id: int) -> ReportData:
        """Fetch report configuration with retry policy."""
        return await workflow.execute_activity(
            fetch_report_config,
            report_id,
            start_to_close_timeout=timedelta(seconds=30),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=10),
                maximum_attempts=3,
                backoff_coefficient=2.0,
            ),
        )

    async def _execute_query(self, runtime_parameters: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """Execute report query with retry policy."""
        return await workflow.execute_activity(
            execute_report_query,
            args=[self._report_data, runtime_parameters],
            start_to_close_timeout=timedelta(minutes=10),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=2),
                maximum_interval=timedelta(seconds=30),
                maximum_attempts=3,
                backoff_coefficient=2.0,
            ),
        )

    async def _generate_files(self, query_result: Dict[str, Any]) -> List[str]:
        """Generate report files with retry policy."""
        return await workflow.execute_activity(
            generate_report_files,
            args=[self._report_data, query_result],
            start_to_close_timeout=timedelta(minutes=5),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=2),
                maximum_interval=timedelta(seconds=20),
                maximum_attempts=3,
                backoff_coefficient=2.0,
            ),
        )

    async def _send_email(self) -> bool:
        """Send report email with retry policy."""
        try:
            return await workflow.execute_activity(
                send_report_email,
                args=[self._report_data, self._generated_files],
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=5),
                    maximum_interval=timedelta(seconds=30),
                    maximum_attempts=3,
                    backoff_coefficient=2.0,
                ),
            )
        except Exception as e:
            workflow.logger.warning("Failed to send email, continuing workflow", error=str(e))
            return False

    async def _archive_files(self) -> bool:
        """Archive files with retry policy."""
        try:
            return await workflow.execute_activity(
                archive_report_files,
                self._generated_files,
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=2),
                    maximum_interval=timedelta(seconds=10),
                    maximum_attempts=2,
                    backoff_coefficient=2.0,
                ),
            )
        except Exception as e:
            workflow.logger.warning("Failed to archive files, continuing workflow", error=str(e))
            return False

    async def _log_execution_start(self, workflow_config_id: int) -> int:
        """Log workflow execution start."""
        return await workflow.execute_activity(
            log_workflow_execution,
            args=[workflow_config_id, "Running", self._start_time, None],
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=5),
                maximum_attempts=2,
                backoff_coefficient=2.0,
            ),
        )

    async def _log_execution_complete(
        self, workflow_config_id: int, status: str, error_message: Optional[str] = None
    ) -> int:
        """Log workflow execution completion."""
        return await workflow.execute_activity(
            log_workflow_execution,
            args=[workflow_config_id, status, self._start_time, error_message],
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(
                initial_interval=timedelta(seconds=1),
                maximum_interval=timedelta(seconds=5),
                maximum_attempts=2,
                backoff_coefficient=2.0,
            ),
        )

    @workflow.query(name="get_status")
    def get_status(self) -> Dict[str, Any]:
        """
        Query workflow status (can be called while workflow is running).

        Returns:
            Current workflow status
        """
        return {
            "report_name": self._report_data.report_name if self._report_data else None,
            "execution_id": self._execution_id,
            "generated_files": self._generated_files,
            "start_time": self._start_time.isoformat(),
            "elapsed_seconds": (datetime.utcnow() - self._start_time).total_seconds(),
        }

    @workflow.signal
    async def cancel_workflow(self) -> None:
        """
        Signal to cancel the workflow gracefully.
        """
        workflow.logger.info("Workflow cancellation requested")
        raise ApplicationError("Workflow cancelled by user")
