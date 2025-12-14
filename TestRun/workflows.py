"""
Temporal Workflow for CSV Report Generation.
Simple workflow that orchestrates fetching config, executing query, and generating CSV.
"""

from datetime import timedelta
from typing import Dict, Any, Optional

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from activities import (
        fetch_report_config,
        execute_report_query,
        generate_csv_file,
        encrypt_files,
        archive_files,
        send_report_email,
    )
    from models import ReportConfig, QueryResult
    from workflow_logging import (
        get_or_create_workflow_config,
        log_workflow_start,
        log_workflow_completion,
    )
    from config import settings


@workflow.defn(name="GenerateCSVReportWorkflow")
class GenerateCSVReportWorkflow:
    """
    Simple workflow to generate CSV reports.

    Steps:
    1. Fetch report configuration from database
    2. Execute stored procedure to get data
    3. Generate CSV file(s)
    """

    @workflow.run
    async def run(
        self, report_id: int, runtime_parameters: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Execute the CSV report generation workflow.

        Args:
            report_id: ID of the report to generate
            runtime_parameters: Optional parameters to override defaults

        Returns:
            Dictionary with execution results
        """
        temporal_workflow_id = workflow.info().workflow_id
        temporal_run_id = workflow.info().run_id

        workflow.logger.info(
            f"Starting CSV report generation - report_id={report_id}, workflow_id={temporal_workflow_id}"
        )

        # Initialize execution_id for logging
        execution_id = None

        try:
            # Get or create workflow config and log start
            workflow_config_id = get_or_create_workflow_config(
                report_id, settings.temporal.task_queue
            )
            execution_id = log_workflow_start(
                workflow_config_id, temporal_workflow_id, temporal_run_id
            )

            workflow.logger.info(
                f"Workflow execution logged - execution_id={execution_id}"
            )
            # Step 1: Fetch report configuration
            report_config: ReportConfig = await workflow.execute_activity(
                fetch_report_config,
                args=[report_id, execution_id],
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=1),
                    maximum_interval=timedelta(seconds=10),
                    maximum_attempts=3,
                    backoff_coefficient=2.0,
                ),
            )

            workflow.logger.info(
                f"Report config fetched - report_name={report_config.report_name}"
            )

            # Step 2: Execute query to get data
            query_result: QueryResult = await workflow.execute_activity(
                execute_report_query,
                args=[report_config, runtime_parameters, execution_id],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=2),
                    maximum_interval=timedelta(seconds=30),
                    maximum_attempts=3,
                    backoff_coefficient=2.0,
                ),
            )

            workflow.logger.info(
                f"Query executed - rows_returned={query_result.row_count}"
            )

            # Step 3: Generate CSV file(s)
            generated_files = await workflow.execute_activity(
                generate_csv_file,
                args=[report_config, query_result, execution_id],
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=RetryPolicy(
                    initial_interval=timedelta(seconds=2),
                    maximum_interval=timedelta(seconds=20),
                    maximum_attempts=3,
                    backoff_coefficient=2.0,
                ),
            )

            workflow.logger.info(
                f"CSV files generated - file_count={len(generated_files)}"
            )

            # Step 4: Encrypt files if enabled
            encrypted_files = generated_files
            if report_config.encryption_enabled:
                encrypted_files = await workflow.execute_activity(
                    encrypt_files,
                    args=[report_config, generated_files, None, execution_id],
                    start_to_close_timeout=timedelta(minutes=2),
                    retry_policy=RetryPolicy(
                        initial_interval=timedelta(seconds=2),
                        maximum_interval=timedelta(seconds=20),
                        maximum_attempts=3,
                        backoff_coefficient=2.0,
                    ),
                )
                workflow.logger.info(
                    f"Files encrypted - encrypted_count={len([f for f in encrypted_files if f.endswith('.encrypted')])}"
                )

            # Step 5: Archive files if enabled
            archived = False
            if report_config.archive_enabled:
                archived = await workflow.execute_activity(
                    archive_files,
                    args=[report_config, encrypted_files, execution_id],
                    start_to_close_timeout=timedelta(minutes=2),
                    retry_policy=RetryPolicy(
                        initial_interval=timedelta(seconds=2),
                        maximum_interval=timedelta(seconds=20),
                        maximum_attempts=3,
                        backoff_coefficient=2.0,
                    ),
                )
                workflow.logger.info(f"Files archived - success={archived}")

            # Step 6: Send email if enabled (send encrypted files if encryption was done)
            email_sent = False
            if report_config.email_enabled:
                email_sent = await workflow.execute_activity(
                    send_report_email,
                    args=[report_config, encrypted_files, execution_id],
                    start_to_close_timeout=timedelta(minutes=2),
                    retry_policy=RetryPolicy(
                        initial_interval=timedelta(seconds=5),
                        maximum_interval=timedelta(seconds=30),
                        maximum_attempts=3,
                        backoff_coefficient=2.0,
                    ),
                )
                workflow.logger.info(f"Email sent - success={email_sent}")

            # Log successful completion
            if execution_id:
                log_workflow_completion(
                    execution_id=execution_id,
                    status="Success",
                    row_count=query_result.row_count,
                    files_generated=len(encrypted_files),
                )

            # Return success result
            result = {
                "success": True,
                "report_id": report_id,
                "report_name": report_config.report_name,
                "generated_files": encrypted_files,
                "row_count": query_result.row_count,
                "encrypted": report_config.encryption_enabled,
                "archived": archived,
                "email_sent": email_sent,
                "execution_id": execution_id,
            }

            workflow.logger.info(
                f"Workflow completed successfully - report_id={report_id}, execution_id={execution_id}"
            )

            return result

        except Exception as e:
            workflow.logger.error(
                f"Workflow failed - report_id={report_id}, error={str(e)}"
            )

            # Log failure
            if execution_id:
                log_workflow_completion(
                    execution_id=execution_id, status="Failed", error_message=str(e)
                )

            return {
                "success": False,
                "report_id": report_id,
                "error": str(e),
                "execution_id": execution_id,
            }
