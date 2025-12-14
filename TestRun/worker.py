"""
Temporal Worker - Runs activities and workflows.
Start this before triggering workflows from CLI.
"""

import asyncio
import structlog
from temporalio.client import Client
from temporalio.worker import Worker

from config import settings
from workflows import GenerateCSVReportWorkflow
from activities import (
    fetch_report_config,
    execute_report_query,
    generate_csv_file,
    encrypt_files,
    archive_files,
    send_report_email,
)


logger = structlog.get_logger(__name__)


async def main():
    """Start the Temporal worker."""

    logger.info(
        "Starting Temporal worker",
        host=settings.temporal.host,
        namespace=settings.temporal.namespace,
        task_queue=settings.temporal.task_queue,
    )

    # Connect to Temporal server
    client = await Client.connect(
        settings.temporal.host,
        namespace=settings.temporal.namespace,
    )

    # Create worker
    worker = Worker(
        client,
        task_queue=settings.temporal.task_queue,
        workflows=[GenerateCSVReportWorkflow],
        activities=[
            fetch_report_config,
            execute_report_query,
            generate_csv_file,
            encrypt_files,
            archive_files,
            send_report_email,
        ],
    )

    logger.info("Worker started successfully", task_queue=settings.temporal.task_queue)

    # Run the worker
    await worker.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error("Worker failed", error=str(e))
        raise
