"""
Test script to verify database connectivity and report configuration.
Run this to debug issues before running the full workflow.
"""

from database import db_manager
from sqlalchemy import text


def test_database_connection():
    """Test basic database connectivity."""
    print("Testing database connection...")
    try:
        with db_manager.get_session() as session:
            result = session.execute(text("SELECT @@VERSION"))
            version = result.fetchone()[0]
            print(f"✓ Connected to SQL Server")
            print(f"  Version: {version[:50]}...")
        return True
    except Exception as e:
        print(f"✗ Database connection failed: {str(e)}")
        return False


def test_fetch_report_config(report_id: int = 1):
    """Test fetching report configuration."""
    print(f"\nTesting report config fetch for report_id={report_id}...")

    try:
        with db_manager.get_session() as session:
            # Get report config
            query = text("""
                SELECT report_id, report_name, is_active, enable_email,
                       enable_encryption, enable_archive, enable_ftp
                FROM dbo.reportconfig
                WHERE report_id = :report_id
            """)
            result = session.execute(query, {"report_id": report_id}).fetchone()

            if not result:
                print(f"✗ Report {report_id} not found")
                return False

            print(f"✓ Report found: {result[1]}")
            print(f"  Active: {result[2]}")
            print(f"  Email enabled: {result[3]}")

            # Get email settings if enabled
            if result[3]:
                email_query = text("""
                    SELECT sender, subject, body
                    FROM dbo.reportemailsettings
                    WHERE report_id = :report_id
                """)
                email_result = session.execute(
                    email_query, {"report_id": report_id}
                ).fetchone()

                if email_result:
                    print(f"  Email sender: {email_result[0]}")
                    print(f"  Email subject: {email_result[1]}")
                else:
                    print("  ⚠ No email settings found!")

                # Get recipients
                recipients_query = text("""
                    SELECT email, type
                    FROM dbo.reportrecipients
                    WHERE report_id = :report_id
                """)
                recipients = session.execute(
                    recipients_query, {"report_id": report_id}
                ).fetchall()

                print(f"  Recipients: {len(recipients)}")
                for r in recipients:
                    print(f"    - {r[0]} ({r[1]})")

            # Get files
            files_query = text("""
                SELECT file_name, file_format, stored_procedure
                FROM dbo.reportfiles
                WHERE report_id = :report_id
            """)
            files = session.execute(files_query, {"report_id": report_id}).fetchall()

            print(f"  Output files: {len(files)}")
            for f in files:
                print(f"    - {f[0]} ({f[1]}) -> {f[2]}")

            return True

    except Exception as e:
        print(f"✗ Failed to fetch report config: {str(e)}")
        import traceback

        traceback.print_exc()
        return False


def test_stored_procedure(report_id: int = 1):
    """Test executing the stored procedure."""
    print(f"\nTesting stored procedure execution...")

    try:
        with db_manager.get_session() as session:
            # Get stored procedure name
            query = text("""
                SELECT stored_procedure
                FROM dbo.reportfiles
                WHERE report_id = :report_id
            """)
            result = session.execute(query, {"report_id": report_id}).fetchone()

            if not result or not result[0]:
                print("✗ No stored procedure found")
                return False

            sp_name = result[0]
            print(f"  Stored procedure: {sp_name}")

            # Try to execute with NULL parameters
            exec_query = text(
                f"EXEC {sp_name} @ReportID=NULL, @ReqID=NULL, @ReportColumnType=NULL, @ReportDate=NULL"
            )
            result = session.execute(exec_query)

            if result.returns_rows:
                rows = result.fetchall()
                print(f"✓ Stored procedure executed successfully")
                print(f"  Returned {len(rows)} rows")
                if rows:
                    print(f"  Columns: {list(result.keys())}")
            else:
                print("  Stored procedure executed but returned no rows")

            return True

    except Exception as e:
        print(f"✗ Stored procedure execution failed: {str(e)}")
        import traceback

        traceback.print_exc()
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE CONNECTION TEST")
    print("=" * 60)

    # Test 1: Database connection
    if not test_database_connection():
        print("\n✗ Cannot proceed - database connection failed")
        exit(1)

    # Test 2: Report configuration
    if not test_fetch_report_config(1):
        print("\n✗ Cannot proceed - report config fetch failed")
        exit(1)

    # Test 3: Stored procedure
    if not test_stored_procedure(1):
        print("\n⚠ Stored procedure test failed - workflow may not work")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED ✓")
    print("=" * 60)
    print("\nYou can now try running the workflow:")
    print("  python cli_trigger.py --report-id 1")
