"""
Database connection and query execution utilities.
Handles MSSQL connections with Windows Authentication and stored procedure execution.
"""

import structlog
from contextlib import contextmanager
from typing import Generator, Optional, Dict, Any, List
from urllib.parse import quote_plus

from sqlalchemy import create_engine, text, event
from sqlalchemy.engine import Engine, Connection
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from sqlalchemy.exc import SQLAlchemyError

from config import settings


logger = structlog.get_logger(__name__)


class DatabaseManager:
    """
    Singleton database manager with connection pooling.
    Handles MSSQL connections with Windows Authentication.
    """

    _instance: Optional["DatabaseManager"] = None
    _engine: Optional[Engine] = None
    _session_factory: Optional[sessionmaker] = None

    def __new__(cls) -> "DatabaseManager":
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._engine is None:
            self._initialize_engine()

    def _initialize_engine(self) -> None:
        """Initialize SQLAlchemy engine with connection pooling."""
        try:
            # Get connection string from settings
            connection_string = settings.database.connection_string

            # URL-encode the connection string for SQLAlchemy
            connection_url = (
                f"mssql+pyodbc:///?odbc_connect={quote_plus(connection_string)}"
            )

            # Create engine with production-ready pool settings
            self._engine = create_engine(
                connection_url,
                poolclass=QueuePool,
                pool_size=5,  # Number of connections to maintain
                max_overflow=10,  # Additional connections when pool is full
                pool_pre_ping=True,  # Test connections before using
                pool_recycle=1800,  # Recycle connections after 30 minutes
                pool_timeout=30,  # Wait max 30s for a connection from pool
                echo=False,  # Set to True for SQL debugging
                future=True,
                connect_args={
                    "timeout": 15,  # Connection timeout
                },
            )

            # Create session factory
            self._session_factory = sessionmaker(
                bind=self._engine,
                autocommit=False,
                autoflush=False,
                expire_on_commit=False,
            )

            # Set up event listeners
            self._setup_event_listeners()

            logger.info(
                "Database engine initialized",
                server=settings.database.server,
                database=settings.database.name,
            )

        except Exception as e:
            logger.error("Failed to initialize database engine", error=str(e))
            raise

    def _setup_event_listeners(self) -> None:
        """Set up SQLAlchemy event listeners for monitoring."""

        @event.listens_for(self._engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            logger.debug("New database connection established")

        @event.listens_for(self._engine, "close")
        def receive_close(dbapi_conn, connection_record):
            logger.debug("Database connection closed")

    @property
    def engine(self) -> Engine:
        """Get the database engine."""
        if self._engine is None:
            raise RuntimeError("Database engine not initialized")
        return self._engine

    @property
    def session_factory(self) -> sessionmaker:
        """Get the session factory."""
        if self._session_factory is None:
            raise RuntimeError("Session factory not initialized")
        return self._session_factory

    @contextmanager
    def get_session(self) -> Generator[Session, None, None]:
        """
        Context manager for database sessions with automatic cleanup.

        Usage:
            with db_manager.get_session() as session:
                result = session.execute(text("SELECT 1"))
        """
        session: Session = None
        connection = None
        try:
            # Get connection from pool
            connection = self._engine.connect()
            # Create session bound to this connection
            session = Session(bind=connection, autocommit=False, autoflush=False)
            yield session
            session.commit()
        except Exception as e:
            if session:
                session.rollback()
            logger.error("Database session error", error=str(e))
            raise
        finally:
            if session:
                session.close()
            if connection:
                connection.close()  # Return connection to pool

    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            with self.get_session() as session:
                session.execute(text("SELECT 1"))
            logger.info("Database connection test successful")
            return True
        except Exception as e:
            logger.error("Database connection test failed", error=str(e))
            return False

    def close(self) -> None:
        """Close all database connections and dispose of the engine."""
        if self._engine:
            self._engine.dispose()
            logger.info("Database engine disposed")


def execute_stored_procedure(
    session: Session, procedure_name: str, parameters: Optional[Dict[str, Any]] = None
) -> List[Dict[str, Any]]:
    """
    Execute a stored procedure and return results as list of dictionaries.

    Args:
        session: SQLAlchemy session
        procedure_name: Fully qualified procedure name (e.g., 'crpt.pGetClientSMFExtract')
        parameters: Dictionary of parameter names and values

    Returns:
        List of dictionaries representing rows

    Example:
        params = {'ReportID': 1, 'ReportDate': '2025-11-19'}
        results = execute_stored_procedure(session, 'crpt.pGetClientSMFExtract', params)
    """
    try:
        # Build parameter string for EXEC statement
        param_parts = []
        if parameters:
            for key, value in parameters.items():
                if value is None:
                    param_parts.append(f"@{key} = NULL")
                elif isinstance(value, (int, float)):
                    param_parts.append(f"@{key} = {value}")
                elif isinstance(value, str):
                    # Escape single quotes in string values
                    escaped_value = value.replace("'", "''")
                    param_parts.append(f"@{key} = '{escaped_value}'")
                else:
                    # Handle other types (dates, booleans, etc.)
                    param_parts.append(f"@{key} = '{value}'")

        param_string = ", ".join(param_parts) if param_parts else ""

        # Build EXEC statement
        if param_string:
            sql_statement = f"EXEC {procedure_name} {param_string}"
        else:
            sql_statement = f"EXEC {procedure_name}"

        logger.info(
            "Executing stored procedure",
            procedure=procedure_name,
            parameters=parameters,
            sql_statement=sql_statement,
        )

        # Set session options to match SSMS defaults
        session.execute(text("SET NOCOUNT ON"))
        session.execute(text("SET ANSI_NULLS ON"))
        session.execute(text("SET ANSI_WARNINGS ON"))
        session.execute(text("SET QUOTED_IDENTIFIER ON"))

        # Execute the stored procedure
        result = session.execute(text(sql_statement))

        # Convert results to list of dictionaries
        rows = []
        if result.returns_rows:
            columns = list(result.keys())
            for row in result:
                row_dict = {}
                for i, column in enumerate(columns):
                    row_dict[column] = row[i]
                rows.append(row_dict)

            # Close the result set to free resources
            result.close()

        logger.info(
            "Stored procedure executed successfully",
            procedure=procedure_name,
            rows_returned=len(rows),
        )

        return rows

    except SQLAlchemyError as e:
        logger.error(
            "Failed to execute stored procedure", procedure=procedure_name, error=str(e)
        )
        raise
    except Exception as e:
        logger.error(
            "Unexpected error executing stored procedure",
            procedure=procedure_name,
            error=str(e),
        )
        raise


# Global singleton instance
db_manager = DatabaseManager()
