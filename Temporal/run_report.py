"""
Manual Report Execution CLI
Allows running report workflows from the command line.
"""

import asyncio
import argparse
import json
import sys
from datetime import datetime
from typing import Dict, Any, Optional

import structlog
from temporalio.client import Client

from config import settings
from workflows import ReportGenerationWorkflow


logger = structlog.get_logger(__name__)


async def execute_report(
    report_id: int,
    parameters: Optional[Dict[str, Any]] = None,
    workflow_config_id: Optional[int] = None,
    wait_for_result: bool = True,
) -> Dict[str, Any]:
    """
    Execute a report workflow manually.

    Args:
        report_id: ID of the report to execute
        parameters: Optional runtime parameters
        workflow_config_id: Optional workflow config ID
        wait_for_result: If True, wait for workflow completion

    Returns:
        Workflow execution result
    """
    try:
        # Connect to Temporal
        logger.info("Connecting to Temporal server", host=settings.temporal.host)
        client = await Client.connect(settings.temporal.host, namespace=settings.temporal.namespace)

        # Generate workflow ID
        workflow_id = (
            f"{settings.temporal.workflow_id_prefix}-"
            f"{report_id}-"
            f"{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}"
        )

        logger.info("Starting report workflow", report_id=report_id, workflow_id=workflow_id)

        # Start workflow
        handle = await client.start_workflow(
            ReportGenerationWorkflow.run,
            args=[report_id, parameters, workflow_config_id],
            id=workflow_id,
            task_queue=settings.temporal.task_queue,
        )

        print(f"\n✓ Workflow started successfully!")
        print(f"  Workflow ID: {handle.id}")
        print(f"  Run ID: {handle.run_id}")

        if wait_for_result:
            print(f"\n⏳ Waiting for workflow to complete...")
            result = await handle.result()

            print(f"\n✓ Workflow completed!")
            print(f"\n📊 Results:")
            print(json.dumps(result, indent=2, default=str))

            return result
        else:
            print(f"\n⚡ Workflow is running in the background")
            print(f"   Use 'python run_report.py status {workflow_id}' to check status")

            return {"workflow_id": handle.id, "run_id": handle.run_id, "status": "running"}

    except Exception as e:
        logger.error("Failed to execute report", error=str(e))
        print(f"\n✗ Error: {str(e)}", file=sys.stderr)
        raise


async def check_workflow_status(workflow_id: str) -> Dict[str, Any]:
    """
    Check the status of a workflow.

    Args:
        workflow_id: Workflow ID to check

    Returns:
        Workflow status information
    """
    try:
        client = await Client.connect(settings.temporal.host, namespace=settings.temporal.namespace)

        handle = client.get_workflow_handle(workflow_id)

        print(f"\n📊 Workflow Status")
        print(f"  Workflow ID: {workflow_id}")
        print(f"  Run ID: {handle.run_id}")

        try:
            # Try to get result (only works if workflow is complete)
            result = await handle.result()
            print(f"  Status: ✓ Completed")
            print(f"\n📄 Results:")
            print(json.dumps(result, indent=2, default=str))
            return result

        except Exception:
            # Workflow is still running, query its status
            try:
                status_info = await handle.query(ReportGenerationWorkflow.get_status)
                print(f"  Status: ⏳ Running")
                print(f"\n📄 Current Status:")
                print(json.dumps(status_info, indent=2, default=str))
                return status_info
            except Exception as e:
                print(f"  Status: ✗ Failed or Unknown")
                print(f"  Error: {str(e)}")
                return {"status": "error", "error": str(e)}

    except Exception as e:
        logger.error("Failed to check workflow status", error=str(e))
        print(f"\n✗ Error: {str(e)}", file=sys.stderr)
        raise


async def cancel_workflow(workflow_id: str) -> None:
    """
    Cancel a running workflow.

    Args:
        workflow_id: Workflow ID to cancel
    """
    try:
        client = await Client.connect(settings.temporal.host, namespace=settings.temporal.namespace)

        handle = client.get_workflow_handle(workflow_id)
        await handle.cancel()

        print(f"\n✓ Workflow cancellation requested")
        print(f"  Workflow ID: {workflow_id}")

    except Exception as e:
        logger.error("Failed to cancel workflow", error=str(e))
        print(f"\n✗ Error: {str(e)}", file=sys.stderr)
        raise


async def list_reports() -> None:
    """List all available reports."""
    from database import db_manager
    from models import ReportConfig

    try:
        with db_manager.get_session() as session:
            reports = session.query(ReportConfig).filter(ReportConfig.is_active == True).all()

            if not reports:
                print("\nNo active reports found")
                return

            print(f"\n📋 Available Reports ({len(reports)}):\n")
            print(f"{'ID':<6} {'Name':<30} {'Email':<8} {'Schedule':<20}")
            print("-" * 70)

            for report in reports:
                print(
                    f"{report.report_id:<6} "
                    f"{report.report_name:<30} "
                    f"{'Yes' if report.enable_email else 'No':<8} "
                    f"{report.schedule_cron or 'Manual':<20}"
                )

            print()

    except Exception as e:
        logger.error("Failed to list reports", error=str(e))
        print(f"\n✗ Error: {str(e)}", file=sys.stderr)
        raise


def main():
    """Main CLI entry point."""
    # Configure logging
    structlog.configure(
        processors=[
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.add_log_level,
            structlog.processors.ConsoleRenderer(),
        ]
    )

    parser = argparse.ArgumentParser(
        description="Manually execute report generation workflows",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # List all available reports
  python run_report.py list
  
  # Execute a report (wait for completion)
  python run_report.py execute 1
  
  # Execute a report with parameters
  python run_report.py execute 1 --params '{"StartDate": "2025-01-01", "EndDate": "2025-01-31"}'
  
  # Execute a report in background
  python run_report.py execute 1 --no-wait
  
  # Check workflow status
  python run_report.py status report-workflow-1-20251118-120000
  
  # Cancel a workflow
  python run_report.py cancel report-workflow-1-20251118-120000
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # List command
    subparsers.add_parser("list", help="List all available reports")

    # Execute command
    execute_parser = subparsers.add_parser("execute", help="Execute a report")
    execute_parser.add_argument("report_id", type=int, help="Report ID to execute")
    execute_parser.add_argument(
        "--params", type=str, help="Runtime parameters as JSON string", default=None
    )
    execute_parser.add_argument(
        "--workflow-config-id", type=int, help="Workflow config ID for logging", default=None
    )
    execute_parser.add_argument(
        "--no-wait", action="store_true", help="Don't wait for workflow to complete"
    )

    # Status command
    status_parser = subparsers.add_parser("status", help="Check workflow status")
    status_parser.add_argument("workflow_id", type=str, help="Workflow ID to check")

    # Cancel command
    cancel_parser = subparsers.add_parser("cancel", help="Cancel a workflow")
    cancel_parser.add_argument("workflow_id", type=str, help="Workflow ID to cancel")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        if args.command == "list":
            asyncio.run(list_reports())

        elif args.command == "execute":
            parameters = None
            if args.params:
                try:
                    parameters = json.loads(args.params)
                except json.JSONDecodeError as e:
                    print(f"✗ Invalid JSON in --params: {e}", file=sys.stderr)
                    sys.exit(1)

            asyncio.run(
                execute_report(
                    args.report_id,
                    parameters,
                    args.workflow_config_id,
                    wait_for_result=not args.no_wait,
                )
            )

        elif args.command == "status":
            asyncio.run(check_workflow_status(args.workflow_id))

        elif args.command == "cancel":
            asyncio.run(cancel_workflow(args.workflow_id))

    except KeyboardInterrupt:
        print("\n\n⚠ Interrupted by user")
        sys.exit(130)
    except Exception as e:
        print(f"\n✗ Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
