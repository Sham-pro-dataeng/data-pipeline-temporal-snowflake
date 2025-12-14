"""
Database models matching the SQL schema.
Production-ready with proper typing and relationships.
"""

from datetime import datetime
from typing import List, Optional
from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    CheckConstraint,
    create_engine,
    event,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, Session
from sqlalchemy.pool import QueuePool


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class ReportConfig(Base):
    """Main report configuration table."""

    __tablename__ = "reportconfig"
    __table_args__ = {"schema": "dbo"}

    report_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_name: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    schedule_cron: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    enable_email: Mapped[bool] = mapped_column(Boolean, default=False)
    enable_encryption: Mapped[bool] = mapped_column(Boolean, default=False)
    enable_archive: Mapped[bool] = mapped_column(Boolean, default=False)
    enable_ftp: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # Relationships
    parameters: Mapped[List["ReportParameter"]] = relationship(
        "ReportParameter", back_populates="report", cascade="all, delete-orphan"
    )
    email_settings: Mapped[List["ReportEmailSettings"]] = relationship(
        "ReportEmailSettings", back_populates="report", cascade="all, delete-orphan"
    )
    recipients: Mapped[List["ReportRecipient"]] = relationship(
        "ReportRecipient", back_populates="report", cascade="all, delete-orphan"
    )
    files: Mapped[List["ReportFile"]] = relationship(
        "ReportFile", back_populates="report", cascade="all, delete-orphan"
    )
    workflow_configs: Mapped[List["WorkflowConfig"]] = relationship(
        "WorkflowConfig", back_populates="report", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ReportConfig(id={self.report_id}, name='{self.report_name}')>"


class ReportParameter(Base):
    """Report parameters for dynamic filtering."""

    __tablename__ = "reportparameters"
    __table_args__ = {"schema": "dbo"}

    parameter_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbo.reportconfig.report_id", ondelete="CASCADE"), nullable=False
    )
    param_name: Mapped[str] = mapped_column(String(100), nullable=False)
    param_type: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    param_default_value: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    report: Mapped["ReportConfig"] = relationship("ReportConfig", back_populates="parameters")

    def __repr__(self) -> str:
        return f"<ReportParameter(id={self.parameter_id}, name='{self.param_name}')>"


class ReportEmailSettings(Base):
    """Email configuration for reports."""

    __tablename__ = "reportemailsettings"
    __table_args__ = {"schema": "dbo"}

    email_setting_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbo.reportconfig.report_id", ondelete="CASCADE"), nullable=False
    )
    sender: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    subject: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    body: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    report: Mapped["ReportConfig"] = relationship("ReportConfig", back_populates="email_settings")

    def __repr__(self) -> str:
        return f"<ReportEmailSettings(id={self.email_setting_id}, report_id={self.report_id})>"


class ReportRecipient(Base):
    """Email recipients for reports."""

    __tablename__ = "reportrecipients"
    __table_args__ = (
        CheckConstraint("type IN ('To', 'Cc', 'Bcc')", name="chk_recipient_type"),
        {"schema": "dbo"},
    )

    recipient_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbo.reportconfig.report_id", ondelete="CASCADE"), nullable=False
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    report: Mapped["ReportConfig"] = relationship("ReportConfig", back_populates="recipients")

    def __repr__(self) -> str:
        return (
            f"<ReportRecipient(id={self.recipient_id}, email='{self.email}', type='{self.type}')>"
        )


class ReportFile(Base):
    """Output file definitions for reports."""

    __tablename__ = "reportfiles"
    __table_args__ = (
        CheckConstraint("file_format IN ('CSV', 'XLSX', 'PDF')", name="chk_file_format"),
        {"schema": "dbo"},
    )

    file_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbo.reportconfig.report_id", ondelete="CASCADE"), nullable=False
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    file_format: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    stored_procedure: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    report: Mapped["ReportConfig"] = relationship("ReportConfig", back_populates="files")

    def __repr__(self) -> str:
        return (
            f"<ReportFile(id={self.file_id}, name='{self.file_name}', format='{self.file_format}')>"
        )


class FTPProfile(Base):
    """FTP connection profiles."""

    __tablename__ = "ftpprofiles"
    __table_args__ = {"schema": "dbo"}

    ftp_profile_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    profile_name: Mapped[str] = mapped_column(String(100), nullable=False)
    server_url: Mapped[str] = mapped_column(String(255), nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    password: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    port: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    use_ftps: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    def __repr__(self) -> str:
        return f"<FTPProfile(id={self.ftp_profile_id}, name='{self.profile_name}')>"


class WorkflowConfig(Base):
    """Temporal workflow configuration."""

    __tablename__ = "workflowconfig"
    __table_args__ = {"schema": "dbo"}

    workflow_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("dbo.reportconfig.report_id", ondelete="CASCADE"), nullable=False
    )
    task_queue: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    retry_policy: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    schedule_cron: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationships
    report: Mapped["ReportConfig"] = relationship("ReportConfig", back_populates="workflow_configs")
    execution_logs: Mapped[List["WorkflowExecutionLog"]] = relationship(
        "WorkflowExecutionLog", back_populates="workflow", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<WorkflowConfig(id={self.workflow_id}, report_id={self.report_id})>"


class WorkflowExecutionLog(Base):
    """Workflow execution audit log."""

    __tablename__ = "workflowexecutionlog"
    __table_args__ = {"schema": "dbo"}

    execution_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    workflow_id: Mapped[Optional[int]] = mapped_column(
        Integer, ForeignKey("dbo.workflowconfig.workflow_id", ondelete="CASCADE"), nullable=True
    )
    run_status: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    # Relationships
    workflow: Mapped["WorkflowConfig"] = relationship(
        "WorkflowConfig", back_populates="execution_logs"
    )

    def __repr__(self) -> str:
        return f"<WorkflowExecutionLog(id={self.execution_id}, status='{self.run_status}')>"
