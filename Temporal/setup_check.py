"""
Setup and validation script for the Temporal workflow system.
Run this before first use to validate configuration.
"""

import os
import sys
from pathlib import Path


def print_header(text):
    """Print a formatted header."""
    print(f"\n{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}\n")


def check_python_version():
    """Check Python version."""
    print("Checking Python version...")
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print(f"  ✗ Python 3.10+ required, found {version.major}.{version.minor}")
        return False
    print(f"  ✓ Python {version.major}.{version.minor}.{version.micro}")
    return True


def check_dependencies():
    """Check if required packages are installed."""
    print("\nChecking dependencies...")
    required = ["temporalio", "fastapi", "uvicorn", "sqlalchemy", "pyodbc", "pandas", "structlog"]

    missing = []
    for package in required:
        try:
            __import__(package)
            print(f"  ✓ {package}")
        except ImportError:
            print(f"  ✗ {package} (missing)")
            missing.append(package)

    if missing:
        print(f"\n  Install missing packages:")
        print(f"  pip install {' '.join(missing)}")
        return False

    return True


def check_env_file():
    """Check if .env file exists."""
    print("\nChecking configuration...")
    env_file = Path(".env")

    if not env_file.exists():
        print("  ✗ .env file not found")
        print("  Copy .env.example to .env and configure:")
        print("  copy .env.example .env")
        return False

    print("  ✓ .env file exists")

    # Check for critical variables
    required_vars = [
        "DB_SERVER",
        "DB_USER",
        "DB_PASSWORD",
        "TEMPORAL_HOST",
        "SMTP_HOST",
        "SMTP_USERNAME",
    ]

    with open(env_file) as f:
        content = f.read()

    missing_vars = []
    for var in required_vars:
        if f"{var}=" in content:
            value = content.split(f"{var}=")[1].split("\n")[0].strip()
            if value and value != "your_" in value.lower():
                print(f"  ✓ {var} configured")
            else:
                print(f"  ⚠ {var} needs configuration")
                missing_vars.append(var)
        else:
            print(f"  ✗ {var} missing")
            missing_vars.append(var)

    if missing_vars:
        print(f"\n  Configure these variables in .env file")
        return False

    return True


def check_database_connection():
    """Check database connectivity."""
    print("\nChecking database connection...")
    try:
        from database import db_manager

        if db_manager.test_connection():
            print("  ✓ Database connection successful")
            return True
        else:
            print("  ✗ Database connection failed")
            return False
    except Exception as e:
        print(f"  ✗ Database error: {str(e)}")
        return False


def check_temporal_connection():
    """Check Temporal server connectivity."""
    print("\nChecking Temporal server...")
    try:
        import asyncio
        from temporalio.client import Client
        from config import settings

        async def test_connection():
            try:
                client = await Client.connect(
                    settings.temporal.host, namespace=settings.temporal.namespace
                )
                await client.close()
                return True
            except Exception:
                return False

        result = asyncio.run(test_connection())

        if result:
            print(f"  ✓ Temporal server reachable at {settings.temporal.host}")
            return True
        else:
            print(f"  ✗ Cannot connect to Temporal at {settings.temporal.host}")
            print("  Start Temporal server:")
            print("    - Docker: docker-compose up -d")
            print("    - CLI: temporal-server start-dev")
            return False

    except Exception as e:
        print(f"  ✗ Temporal check failed: {str(e)}")
        return False


def create_directories():
    """Create required directories."""
    print("\nCreating directories...")
    dirs = ["output", "archive", "temp", "logs"]

    for dir_name in dirs:
        dir_path = Path(dir_name)
        if not dir_path.exists():
            dir_path.mkdir(parents=True, exist_ok=True)
            print(f"  ✓ Created {dir_name}/")
        else:
            print(f"  ✓ {dir_name}/ exists")

    return True


def check_database_schema():
    """Check if database tables exist."""
    print("\nChecking database schema...")
    try:
        from database import db_manager
        from sqlalchemy import text

        tables = [
            "reportconfig",
            "reportparameters",
            "reportfiles",
            "reportemailsettings",
            "reportrecipients",
            "workflowconfig",
            "workflowexecutionlog",
        ]

        with db_manager.get_session() as session:
            missing_tables = []
            for table in tables:
                result = session.execute(
                    text(
                        f"SELECT 1 FROM INFORMATION_SCHEMA.TABLES "
                        f"WHERE TABLE_SCHEMA = 'dbo' AND TABLE_NAME = '{table}'"
                    )
                )
                if result.fetchone():
                    print(f"  ✓ dbo.{table}")
                else:
                    print(f"  ✗ dbo.{table} (missing)")
                    missing_tables.append(table)

            if missing_tables:
                print("\n  Run DDL scripts from Release/SQL/DDLs.sql to create tables")
                return False

            return True

    except Exception as e:
        print(f"  ✗ Schema check failed: {str(e)}")
        return False


def main():
    """Main setup validation."""
    print_header("Temporal Workflow System - Setup Validation")

    checks = [
        ("Python Version", check_python_version),
        ("Dependencies", check_dependencies),
        ("Configuration", check_env_file),
        ("Directories", create_directories),
        ("Database Connection", check_database_connection),
        ("Database Schema", check_database_schema),
        ("Temporal Server", check_temporal_connection),
    ]

    results = []
    for name, check_func in checks:
        try:
            result = check_func()
            results.append((name, result))
        except Exception as e:
            print(f"\n  ✗ Unexpected error: {str(e)}")
            results.append((name, False))

    # Summary
    print_header("Setup Summary")

    passed = sum(1 for _, result in results if result)
    total = len(results)

    for name, result in results:
        status = "✓ PASS" if result else "✗ FAIL"
        print(f"  {status:8} {name}")

    print(f"\n  {passed}/{total} checks passed")

    if passed == total:
        print("\n  🎉 System is ready! You can now:")
        print("     1. Start the worker: python worker.py")
        print("     2. Start the API: python api.py")
        print("     3. Run reports: python run_report.py list")
        return 0
    else:
        print("\n  ⚠ Please fix the failed checks before proceeding")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠ Setup interrupted")
        sys.exit(130)
