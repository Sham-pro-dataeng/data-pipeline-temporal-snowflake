"""
Example test suite for the Report Generation Workflow System.
Demonstrates unit and integration testing patterns.

To run tests:
    pip install pytest pytest-asyncio
    pytest test_workflows.py -v
"""

import pytest
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Worker

# Import components to test
from workflows import ReportGenerationWorkflow
from activities import fetch_report_config, execute_report_query, generate_report_files, ReportData


# ============================================================================
# Unit Tests - Activities
# ============================================================================


@pytest.mark.asyncio
class TestActivities:
    """Unit tests for individual activities."""

    async def test_fetch_report_config_success(self):
        """Test fetching report configuration successfully."""
        # This is a placeholder - you'd mock the database
        # Example pattern:
        with patch("activities.db_manager") as mock_db:
            mock_session = MagicMock()
            mock_db.get_session.return_value.__enter__.return_value = mock_session

            # Mock query result
            mock_report = Mock()
            mock_report.report_id = 1
            mock_report.report_name = "Test Report"
            mock_report.is_active = True
            mock_report.enable_email = True
            mock_report.parameters = []
            mock_report.files = [Mock(stored_procedure="test.proc")]
            mock_report.email_settings = []
            mock_report.recipients = []

            mock_session.query.return_value.filter.return_value.first.return_value = mock_report

            # Call activity
            result = await fetch_report_config(1)

            # Assertions
            assert result.report_id == 1
            assert result.report_name == "Test Report"
            assert result.stored_procedure == "test.proc"

    async def test_fetch_report_config_not_found(self):
        """Test error when report not found."""
        with patch("activities.db_manager") as mock_db:
            mock_session = MagicMock()
            mock_db.get_session.return_value.__enter__.return_value = mock_session
            mock_session.query.return_value.filter.return_value.first.return_value = None

            # Should raise ValueError
            with pytest.raises(ValueError, match="not found"):
                await fetch_report_config(999)

    async def test_execute_report_query_success(self):
        """Test executing report query successfully."""
        report_data = ReportData(
            report_id=1,
            report_name="Test",
            parameters={"param1": "value1"},
            email_enabled=False,
            encryption_enabled=False,
            archive_enabled=False,
            ftp_enabled=False,
            stored_procedure="test.proc",
            output_files=[],
        )

        with patch("activities.execute_stored_procedure") as mock_exec:
            mock_exec.return_value = [
                {"col1": "val1", "col2": "val2"},
                {"col1": "val3", "col2": "val4"},
            ]

            result = await execute_report_query(report_data, None)

            assert result["row_count"] == 2
            assert len(result["data"]) == 2

    async def test_generate_report_files_csv(self):
        """Test generating CSV file."""
        report_data = ReportData(
            report_id=1,
            report_name="Test",
            parameters={},
            email_enabled=False,
            encryption_enabled=False,
            archive_enabled=False,
            ftp_enabled=False,
            stored_procedure="test.proc",
            output_files=[
                {"file_name": "test.csv", "file_format": "CSV", "stored_procedure": "test.proc"}
            ],
        )

        query_result = {"data": [{"col1": "val1", "col2": "val2"}], "row_count": 1}

        with patch("activities.Path") as mock_path:
            mock_path.return_value.mkdir = Mock()

            with patch("pandas.DataFrame.to_csv") as mock_to_csv:
                files = await generate_report_files(report_data, query_result)

                assert len(files) > 0
                mock_to_csv.assert_called_once()


# ============================================================================
# Integration Tests - Workflow
# ============================================================================


@pytest.mark.asyncio
class TestWorkflow:
    """Integration tests for the workflow."""

    async def test_workflow_success_flow(self):
        """Test complete workflow execution."""
        async with await WorkflowEnvironment.start_time_skipping() as env:
            # Create activities with mocked dependencies
            async def mock_fetch_config(report_id: int) -> ReportData:
                return ReportData(
                    report_id=report_id,
                    report_name="Test Report",
                    parameters={},
                    email_enabled=False,
                    encryption_enabled=False,
                    archive_enabled=False,
                    ftp_enabled=False,
                    stored_procedure="test.proc",
                    output_files=[
                        {
                            "file_name": "test.csv",
                            "file_format": "CSV",
                            "stored_procedure": "test.proc",
                        }
                    ],
                )

            async def mock_execute_query(report_data, params):
                return {
                    "data": [{"col1": "val1"}],
                    "row_count": 1,
                    "execution_time": datetime.utcnow().isoformat(),
                }

            async def mock_generate_files(report_data, query_result):
                return ["/tmp/test.csv"]

            async def mock_log_execution(workflow_id, status, started_at, error=None):
                return 1

            # Create worker with mocked activities
            async with Worker(
                env.client,
                task_queue="test-queue",
                workflows=[ReportGenerationWorkflow],
                activities=[
                    mock_fetch_config,
                    mock_execute_query,
                    mock_generate_files,
                    mock_log_execution,
                ],
            ):
                # Execute workflow
                result = await env.client.execute_workflow(
                    ReportGenerationWorkflow.run,
                    args=[1, None, None],
                    id="test-workflow-1",
                    task_queue="test-queue",
                )

                # Assertions
                assert result["success"] is True
                assert result["report_id"] == 1
                assert "generated_files" in result

    async def test_workflow_handles_query_failure(self):
        """Test workflow handles query execution failure."""
        async with await WorkflowEnvironment.start_time_skipping() as env:

            async def mock_fetch_config(report_id: int) -> ReportData:
                return ReportData(
                    report_id=report_id,
                    report_name="Test Report",
                    parameters={},
                    email_enabled=False,
                    encryption_enabled=False,
                    archive_enabled=False,
                    ftp_enabled=False,
                    stored_procedure="test.proc",
                    output_files=[
                        {
                            "file_name": "test.csv",
                            "file_format": "CSV",
                            "stored_procedure": "test.proc",
                        }
                    ],
                )

            async def mock_execute_query(report_data, params):
                raise Exception("Database connection failed")

            async def mock_log_execution(workflow_id, status, started_at, error=None):
                return 1

            async with Worker(
                env.client,
                task_queue="test-queue",
                workflows=[ReportGenerationWorkflow],
                activities=[mock_fetch_config, mock_execute_query, mock_log_execution],
            ):
                result = await env.client.execute_workflow(
                    ReportGenerationWorkflow.run,
                    args=[1, None, None],
                    id="test-workflow-2",
                    task_queue="test-queue",
                )

                # Should return failure result
                assert result["success"] is False
                assert "error" in result


# ============================================================================
# Database Tests
# ============================================================================


@pytest.mark.asyncio
class TestDatabase:
    """Tests for database operations."""

    def test_connection_string_format(self):
        """Test database connection string formatting."""
        from config import DatabaseSettings

        settings = DatabaseSettings(
            server="test-server", user="test-user", password="test-pass", name="test-db"
        )

        conn_str = settings.connection_string

        assert "DRIVER=" in conn_str
        assert "SERVER=test-server" in conn_str
        assert "DATABASE=test-db" in conn_str
        assert "UID=test-user" in conn_str

    @patch("database.create_engine")
    def test_database_manager_initialization(self, mock_create_engine):
        """Test DatabaseManager initialization."""
        from database import DatabaseManager

        # Create instance
        db_manager = DatabaseManager()

        # Verify engine was created
        mock_create_engine.assert_called_once()


# ============================================================================
# API Tests
# ============================================================================


@pytest.mark.asyncio
class TestAPI:
    """Tests for FastAPI endpoints."""

    @pytest.fixture
    def client(self):
        """Create test client."""
        from fastapi.testclient import TestClient
        from api import app

        return TestClient(app)

    def test_health_endpoint(self, client):
        """Test health check endpoint."""
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json()["status"] == "healthy"

    @patch("api.temporal_manager")
    @patch("api.get_db_session")
    def test_list_reports_endpoint(self, mock_db, mock_temporal, client):
        """Test listing reports endpoint."""
        # Mock database session
        mock_session = MagicMock()
        mock_db.return_value = mock_session

        # Mock query result
        mock_session.query.return_value.filter.return_value.all.return_value = []

        response = client.get("/api/v1/reports")

        assert response.status_code == 200
        assert isinstance(response.json(), list)


# ============================================================================
# Configuration Tests
# ============================================================================


class TestConfiguration:
    """Tests for configuration management."""

    def test_settings_load_from_env(self):
        """Test settings load from environment variables."""
        import os
        from config import DatabaseSettings

        # Set environment variables
        os.environ["DB_SERVER"] = "test-server"
        os.environ["DB_USER"] = "test-user"
        os.environ["DB_PASSWORD"] = "test-password"

        settings = DatabaseSettings()

        assert settings.server == "test-server"
        assert settings.user == "test-user"
        assert settings.password == "test-password"

    def test_retry_settings_defaults(self):
        """Test retry settings have proper defaults."""
        from config import RetrySettings

        settings = RetrySettings()

        assert settings.max_activity_retries == 3
        assert settings.activity_retry_backoff == 2
        assert settings.workflow_execution_timeout == 3600


# ============================================================================
# Run Tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
