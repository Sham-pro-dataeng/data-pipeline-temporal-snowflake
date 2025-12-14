"""
Temporal Worker - Runs workflows and activities.
Production-ready with proper lifecycle management.
"""

import asyncio
import signal
import structlog
from typing import Optional

from temporalio.client import Client
from temporalio.worker import Worker

from config import settings
from workflows import ReportGenerationWorkflow
from activities import (
    fetch_report_config,
    execute_report_query,
    generate_report_files,
    send_report_email,
    log_workflow_execution,
    archive_report_files,
)


logger = structlog.get_logger(__name__)


class TemporalWorker:
    """
    Temporal worker manager with graceful shutdown.
    """

    def __init__(self):
        self.client: Optional[Client] = None
        self.worker: Optional[Worker] = None
        self.shutdown_event = asyncio.Event()

    async def start(self) -> None:
        """Start the Temporal worker."""
        try:
            logger.info(
                "Connecting to Temporal server",
                host=settings.temporal.host,
                namespace=settings.temporal.namespace,
            )

            # Connect to Temporal
            self.client = await Client.connect(
                settings.temporal.host, namespace=settings.temporal.namespace
            )

            logger.info("Connected to Temporal server successfully")

            # Create worker
            self.worker = Worker(
                self.client,
                task_queue=settings.temporal.task_queue,
                workflows=[ReportGenerationWorkflow],
                activities=[
                    fetch_report_config,
                    execute_report_query,
                    generate_report_files,
                    send_report_email,
                    log_workflow_execution,
                    archive_report_files,
                ],
                max_concurrent_activities=10,
                max_concurrent_workflow_tasks=10,
            )

            logger.info("Temporal worker started", task_queue=settings.temporal.task_queue)

            # Run worker
            await self.worker.run()

        except Exception as e:
            logger.error("Worker failed to start", error=str(e))
            raise

    async def stop(self) -> None:
        """Stop the worker gracefully."""
        logger.info("Stopping Temporal worker...")

        if self.worker:
            await self.worker.shutdown()

        logger.info("Temporal worker stopped")

    def handle_signal(self, sig) -> None:
        """Handle shutdown signals."""
        logger.info(f"Received signal {sig}, initiating shutdown...")
        self.shutdown_event.set()


async def main() -> None:
    """Main entry point for the worker."""
    # Configure structured logging
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.JSONRenderer(),
        ]
    )

    logger.info("Starting Report Generation Worker")

    # Create worker
    worker = TemporalWorker()

    # Set up signal handlers
    loop = asyncio.get_event_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda s=sig: worker.handle_signal(s))

    try:
        # Start worker in background
        worker_task = asyncio.create_task(worker.start())

        # Wait for shutdown signal
        await worker.shutdown_event.wait()

        # Stop worker
        await worker.stop()

        # Cancel worker task
        worker_task.cancel()
        try:
            await worker_task
        except asyncio.CancelledError:
            pass

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt")
        await worker.stop()
    except Exception as e:
        logger.error("Worker error", error=str(e))
        raise
    finally:
        logger.info("Worker shutdown complete")


if __name__ == "__main__":
    asyncio.run(main())
