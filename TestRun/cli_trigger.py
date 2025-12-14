"""
CLI tool to trigger CSV report generation workflows.
Usage: python cli_trigger.py --report-id 1
"""

import asyncio
import argparse
import json
import structlog
from datetime import datetime
from temporalio.client import Client

from config import settings
from workflows import GenerateCSVReportWorkflow


logger = structlog.get_logger(__name__)


async def trigger_report(
    report_id: int,
    report_id_param: int = None,
    req_id_param: int = None,
    report_column_type: int = None,
    report_date: str = None,
):
    """
    Trigger a report generation workflow.

    Args:
        report_id: Report configuration ID
        report_id_param: ReportID parameter for stored procedure
        req_id_param: ReqID parameter
        report_column_type: ReportColumnType parameter
        report_date: Report date (YYYY-MM-DD)
    """

    logger.info(
        "Connecting to Temporal",
        host=settings.temporal.host,
        namespace=settings.temporal.namespace,
    )

    # Connect to Temporal
    client = await Client.connect(
        settings.temporal.host,
        namespace=settings.temporal.namespace,
    )

    # Build runtime parameters
    runtime_params = {}
    if report_id_param is not None:
        runtime_params["ReportID"] = report_id_param
    if req_id_param is not None:
        runtime_params["ReqID"] = req_id_param
    if report_column_type is not None:
        runtime_params["ReportColumnType"] = report_column_type
    if report_date is not None:
        runtime_params["ReportDate"] = report_date

    # Generate workflow ID
    workflow_id = f"csv-report-{report_id}-{datetime.now().strftime('%Y%m%d-%H%M%S')}"

    logger.info(
        "Starting workflow",
        workflow_id=workflow_id,
        report_id=report_id,
        runtime_params=runtime_params,
    )

    # Start workflow
    handle = await client.start_workflow(
        GenerateCSVReportWorkflow.run,
        args=[report_id, runtime_params if runtime_params else None],
        id=workflow_id,
        task_queue=settings.temporal.task_queue,
    )

    logger.info("Workflow started", workflow_id=handle.id, run_id=handle.result_run_id)

    print(f"\n✓ Workflow started successfully!")
    print(f"  Workflow ID: {handle.id}")
    print(f"  Run ID: {handle.result_run_id}")
    print(f"\nWaiting for workflow to complete...")

    # Wait for result
    result = await handle.result()

    print(f"\n{'='*60}")
    print("WORKFLOW RESULT")
    print(f"{'='*60}")
    print(json.dumps(result, indent=2))
    print(f"{'='*60}\n")

    if result.get("success"):
        print("✓ Report generated successfully!")
        print(f"\nGenerated files:")
        for file_path in result.get("generated_files", []):
            print(f"  - {file_path}")
        print(f"\nTotal rows: {result.get('row_count', 0)}")

        # Show email status
        if result.get("email_sent"):
            print("✓ Email sent successfully")
        elif result.get("email_sent") is False:
            print("ℹ Email not sent (not enabled or no recipients)")
    else:
        print("✗ Report generation failed!")
        print(f"Error: {result.get('error')}")

    return result


def main():
    """Main CLI entry point."""

    parser = argparse.ArgumentParser(
        description="Generate CSV reports using Temporal workflows"
    )

    parser.add_argument(
        "--report-id",
        type=int,
        required=True,
        help="Report configuration ID from reportconfig table",
    )

    parser.add_argument(
        "--report-id-param", type=int, help="ReportID parameter for stored procedure"
    )

    parser.add_argument(
        "--req-id", type=int, help="ReqID parameter for stored procedure"
    )

    parser.add_argument(
        "--report-column-type", type=int, help="ReportColumnType parameter"
    )

    parser.add_argument(
        "--report-date", type=str, help="Report date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    print("\n" + "=" * 60)
    print("CSV REPORT GENERATOR - CLI")
    print("=" * 60)
    print(f"Report ID: {args.report_id}")
    if args.report_id_param:
        print(f"ReportID Parameter: {args.report_id_param}")
    if args.req_id:
        print(f"ReqID Parameter: {args.req_id}")
    if args.report_column_type:
        print(f"ReportColumnType: {args.report_column_type}")
    if args.report_date:
        print(f"Report Date: {args.report_date}")
    print("=" * 60 + "\n")

    try:
        asyncio.run(
            trigger_report(
                report_id=args.report_id,
                report_id_param=args.report_id_param,
                req_id_param=args.req_id,
                report_column_type=args.report_column_type,
                report_date=args.report_date,
            )
        )
    except KeyboardInterrupt:
        print("\n\n✗ Cancelled by user")
    except Exception as e:
        print(f"\n\n✗ Error: {str(e)}")
        logger.error("CLI execution failed", error=str(e))
        raise


if __name__ == "__main__":
    main()
