"""
Database connection and session management utilities.
Production-ready with connection pooling and error handling.
"""

import structlog
from contextlib import contextmanager
from typing import Generator, Optional
from sqlalchemy import create_engine, text, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool
from config import settings


logger = structlog.get_logger(__name__)


class DatabaseManager:
    """Singleton database manager with connection pooling."""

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
        """Initialize the database engine with production settings."""
        try:
            connection_string = settings.database.connection_string

            # Create engine with connection pooling
            self._engine = create_engine(
                f"mssql+pyodbc:///?odbc_connect={connection_string}",
                poolclass=QueuePool,
                pool_size=10,
                max_overflow=20,
                pool_pre_ping=True,  # Verify connections before using
                pool_recycle=3600,  # Recycle connections after 1 hour
                echo=False,  # Set to True for SQL debugging
                future=True,
            )

            # Set up session factory
            self._session_factory = sessionmaker(
                bind=self._engine, autocommit=False, autoflush=False, expire_on_commit=False
            )

            # Set up connection event listeners
            self._setup_event_listeners()

            logger.info("Database engine initialized successfully")

        except Exception as e:
            logger.error("Failed to initialize database engine", error=str(e))
            raise

    def _setup_event_listeners(self) -> None:
        """Set up SQLAlchemy event listeners for monitoring."""

        @event.listens_for(self._engine, "connect")
        def receive_connect(dbapi_conn, connection_record):
            """Log new database connections."""
            logger.debug("New database connection established")

        @event.listens_for(self._engine, "close")
        def receive_close(dbapi_conn, connection_record):
            """Log closed database connections."""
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
        Get a database session with automatic cleanup.

        Usage:
            with db_manager.get_session() as session:
                # Use session
                pass
        """
        session: Session = self.session_factory()
        try:
            yield session
            session.commit()
        except Exception as e:
            session.rollback()
            logger.error("Database session error", error=str(e))
            raise
        finally:
            session.close()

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
        """Close all database connections."""
        if self._engine:
            self._engine.dispose()
            logger.info("Database connections closed")


# Singleton instance
db_manager = DatabaseManager()


def get_db_session() -> Generator[Session, None, None]:
    """
    Dependency function for FastAPI to inject database sessions.

    Usage in FastAPI:
        @app.get("/items")
        def read_items(db: Session = Depends(get_db_session)):
            return db.query(Item).all()
    """
    with db_manager.get_session() as session:
        yield session


def execute_stored_procedure(
    session: Session, procedure_name: str, parameters: Optional[dict] = None
) -> list:
    """
    Execute a stored procedure and return results.

    Args:
        session: Database session
        procedure_name: Name of the stored procedure (e.g., 'crpt.pGetClientSMFExtract')
        parameters: Dictionary of parameter names and values

    Returns:
        List of result rows as dictionaries
    """
    try:
        # Build parameter string
        param_str = ""
        if parameters:
            param_parts = []
            for key, value in parameters.items():
                if value is None:
                    param_parts.append(f"@{key}=NULL")
                elif isinstance(value, str):
                    param_parts.append(f"@{key}='{value}'")
                else:
                    param_parts.append(f"@{key}={value}")
            param_str = ", ".join(param_parts)

        # Execute stored procedure
        query = f"EXEC {procedure_name} {param_str}" if param_str else f"EXEC {procedure_name}"

        logger.info(f"Executing stored procedure", procedure=procedure_name, parameters=parameters)

        result = session.execute(text(query))

        # Convert results to list of dictionaries
        rows = []
        if result.returns_rows:
            columns = result.keys()
            for row in result:
                rows.append(dict(zip(columns, row)))

        logger.info(
            f"Stored procedure executed successfully",
            procedure=procedure_name,
            rows_returned=len(rows),
        )

        return rows

    except Exception as e:
        logger.error(f"Failed to execute stored procedure", procedure=procedure_name, error=str(e))
        raise
