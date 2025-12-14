"""
Configuration management using Pydantic Settings.
Loads from environment variables and .env file.
"""

from typing import Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database connection settings."""

    model_config = SettingsConfigDict(env_prefix="DB_", case_sensitive=False)

    driver: str = Field(default="ODBC Driver 17 for SQL Server")
    server: str = Field(...)
    name: str = Field(default="IDH")
    user: Optional[str] = Field(default=None)
    password: Optional[str] = Field(default=None)
    port: int = Field(default=1433)
    connection_timeout: int = Field(default=30)
    use_windows_auth: bool = Field(default=True)  # Default to Windows Authentication
    trust_server_certificate: bool = Field(default=False)

    @property
    def connection_string(self) -> str:
        """Generate ODBC connection string with Windows Authentication support."""
        conn_parts = [
            f"DRIVER={{{self.driver}}}",
            f"SERVER={self.server},{self.port}",
            f"DATABASE={self.name}",
        ]

        # Use Windows Authentication or SQL Authentication
        if self.use_windows_auth:
            conn_parts.append("Trusted_Connection=yes")
        else:
            if not self.user or not self.password:
                raise ValueError(
                    "User and password required when not using Windows Authentication"
                )
            conn_parts.append(f"UID={self.user}")
            conn_parts.append(f"PWD={self.password}")

        # Add additional settings
        conn_parts.extend(
            [
                f"Connection Timeout={self.connection_timeout}",
                "Encrypt=yes",
                f"TrustServerCertificate={'yes' if self.trust_server_certificate else 'no'}",
            ]
        )

        return ";".join(conn_parts) + ";"


class TemporalSettings(BaseSettings):
    """Temporal server settings."""

    model_config = SettingsConfigDict(env_prefix="TEMPORAL_", case_sensitive=False)

    host: str = Field(default="localhost:7233")
    namespace: str = Field(default="default")
    task_queue: str = Field(default="report-generation-queue")
    workflow_id_prefix: str = Field(default="report-workflow")


class EmailSettings(BaseSettings):
    """Email/SMTP settings."""

    model_config = SettingsConfigDict(env_prefix="SMTP_", case_sensitive=False)

    host: str = Field(...)
    port: int = Field(default=587)
    use_tls: bool = Field(default=True)
    username: str = Field(...)
    password: str = Field(...)


class FileStorageSettings(BaseSettings):
    """File storage settings."""

    model_config = SettingsConfigDict(case_sensitive=False)

    output_dir: str = Field(default="./output")
    archive_dir: str = Field(default="./archive")
    temp_dir: str = Field(default="./temp")
    max_file_size_mb: int = Field(default=100)


class RetrySettings(BaseSettings):
    """Retry policy settings."""

    model_config = SettingsConfigDict(case_sensitive=False)

    max_activity_retries: int = Field(default=3)
    activity_retry_backoff: int = Field(default=2)
    workflow_execution_timeout: int = Field(default=3600)


class APISettings(BaseSettings):
    """FastAPI settings."""

    model_config = SettingsConfigDict(env_prefix="API_", case_sensitive=False)

    host: str = Field(default="0.0.0.0")
    port: int = Field(default=8000)
    workers: int = Field(default=4)
    reload: bool = Field(default=False)


class AppSettings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False
    )

    # Environment
    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")

    # Encryption
    encryption_key: Optional[str] = Field(default=None)

    # Nested settings
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    temporal: TemporalSettings = Field(default_factory=TemporalSettings)
    email: EmailSettings = Field(default_factory=EmailSettings)
    storage: FileStorageSettings = Field(default_factory=FileStorageSettings)
    retry: RetrySettings = Field(default_factory=RetrySettings)
    api: APISettings = Field(default_factory=APISettings)

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        # Initialize nested settings from environment
        self.database = DatabaseSettings()
        self.temporal = TemporalSettings()
        self.email = EmailSettings()
        self.storage = FileStorageSettings()
        self.retry = RetrySettings()
        self.api = APISettings()


# Singleton instance
settings = AppSettings()
