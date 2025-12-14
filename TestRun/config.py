"""
Configuration management for CSV Report Generation.
Loads settings from environment variables and .env file.
"""

from pathlib import Path
from typing import Optional
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from dotenv import load_dotenv

# Load .env file into environment variables
load_dotenv()


class DatabaseSettings(BaseSettings):
    """Database connection settings for MSSQL with Windows Authentication."""

    model_config = SettingsConfigDict(env_prefix="DB_", case_sensitive=False)

    server: str = Field(default="AAM-SQL01-DEV")
    name: str = Field(default="IDH")
    port: int = Field(default=1433)
    driver: str = Field(default="ODBC Driver 17 for SQL Server")
    use_windows_auth: bool = Field(default=True)
    trust_server_certificate: str = Field(default="yes")
    connection_timeout: int = Field(default=30)

    # Only used if Windows Auth is disabled
    user: Optional[str] = Field(default=None)
    password: Optional[str] = Field(default=None)

    @property
    def connection_string(self) -> str:
        """Generate ODBC connection string for pyodbc/SQLAlchemy."""
        parts = [
            f"DRIVER={{{self.driver}}}",
            f"SERVER={self.server},{self.port}",
            f"DATABASE={self.name}",
        ]

        if self.use_windows_auth:
            parts.append("Trusted_Connection=yes")
        else:
            if not self.user or not self.password:
                raise ValueError(
                    "User and password required when not using Windows Auth"
                )
            parts.append(f"UID={self.user}")
            parts.append(f"PWD={self.password}")

        parts.extend(
            [
                f"Connection Timeout={self.connection_timeout}",
                "Encrypt=yes",
                f"TrustServerCertificate={self.trust_server_certificate}",
            ]
        )

        return ";".join(parts)


class TemporalSettings(BaseSettings):
    """Temporal workflow engine settings."""

    model_config = SettingsConfigDict(env_prefix="TEMPORAL_", case_sensitive=False)

    host: str = Field(default="localhost:7233")
    namespace: str = Field(default="default")
    task_queue: str = Field(default="report-test-queue")


class FileStorageSettings(BaseSettings):
    """File storage configuration."""

    model_config = SettingsConfigDict(case_sensitive=False)

    output_dir: str = Field(default="./output")
    archive_dir: str = Field(default="./archive")

    def ensure_directories(self):
        """Create directories if they don't exist."""
        Path(self.output_dir).mkdir(parents=True, exist_ok=True)
        Path(self.archive_dir).mkdir(parents=True, exist_ok=True)


class EmailSettings(BaseSettings):
    """Email/SMTP configuration for sending reports."""

    model_config = SettingsConfigDict(env_prefix="SMTP_", case_sensitive=False)

    host: str = Field(default="localhost")
    port: int = Field(default=25)
    use_tls: bool = Field(default=False)
    username: str = Field(default="")
    password: str = Field(default="")


class EncryptionSettings(BaseSettings):
    """File encryption configuration."""

    model_config = SettingsConfigDict(
        env_prefix="ENCRYPTION_",
        case_sensitive=False,
        extra="ignore",
    )

    password: str = Field(default="")
    enabled_by_default: bool = Field(default=False)


class AppSettings(BaseSettings):
    """Main application settings."""

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    environment: str = Field(default="development")
    log_level: str = Field(default="INFO")
    log_format: str = Field(default="json")


# Global settings instances
database = DatabaseSettings()
temporal = TemporalSettings()
storage = FileStorageSettings()
email = EmailSettings()
encryption = EncryptionSettings()

# Ensure directories exist
storage.ensure_directories()


class Settings:
    """Container for all settings."""

    def __init__(self):
        self.database = database
        self.temporal = temporal
        self.storage = storage
        self.email = email
        self.encryption = encryption


settings = Settings()
