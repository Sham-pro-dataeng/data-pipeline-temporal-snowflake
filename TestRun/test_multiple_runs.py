"""
Test script to run multiple workflow executions in succession.
This helps verify the connection pool fix works correctly.
"""

import asyncio
import sys
from temporalio.client import Client
from config import settings


async def run_multiple_workflows(count: int = 5):
    """Run multiple workflow executions to test connection pool."""

    print(f"Connecting to Temporal at {settings.temporal.host}...")
    client = await Client.connect(
        settings.temporal.host,
        namespace=settings.temporal.namespace,
    )

    results = []

    for i in range(1, count + 1):
        print(f"\n{'='*60}")
        print(f"RUN #{i} of {count}")
        print(f"{'='*60}")

        try:
            # Start workflow
            workflow_id = f"csv-report-test-{i}"
            handle = await client.start_workflow(
                "GenerateCSVReportWorkflow",
                args=[1],  # report_id = 1
                id=workflow_id,
                task_queue=settings.temporal.task_queue,
            )

            print(f"✓ Workflow started: {workflow_id}")

            # Wait for result
            result = await handle.result()

            if result.get("success"):
                print(f"✓ Run #{i} SUCCESS - {result['row_count']} rows")
                results.append({"run": i, "success": True, "rows": result["row_count"]})
            else:
                print(f"✗ Run #{i} FAILED - {result.get('error', 'Unknown error')}")
                results.append(
                    {"run": i, "success": False, "error": result.get("error")}
                )

        except Exception as e:
            print(f"✗ Run #{i} EXCEPTION - {str(e)}")
            results.append({"run": i, "success": False, "error": str(e)})

        # Small delay between runs
        await asyncio.sleep(1)

    # Print summary
    print(f"\n{'='*60}")
    print("SUMMARY")
    print(f"{'='*60}")

    successes = sum(1 for r in results if r["success"])
    failures = len(results) - successes

    print(f"Total runs: {len(results)}")
    print(f"Successful: {successes} ({successes/len(results)*100:.1f}%)")
    print(f"Failed: {failures} ({failures/len(results)*100:.1f}%)")

    if failures > 0:
        print("\nFailed runs:")
        for r in results:
            if not r["success"]:
                print(f"  - Run #{r['run']}: {r.get('error', 'Unknown')}")

    return successes == len(results)


if __name__ == "__main__":
    count = int(sys.argv[1]) if len(sys.argv) > 1 else 5

    print("Testing multiple workflow runs to verify connection pool...")
    print(f"Will execute {count} consecutive workflow runs")

    all_passed = asyncio.run(run_multiple_workflows(count))

    sys.exit(0 if all_passed else 1)
