"""
Data models and structures for report generation.
Defines Pydantic models for type safety and validation.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field


# ============================================================================
# CONFIGURATION MODELS (from database)
# ============================================================================


class ReportParameterModel(BaseModel):
    """Model for report parameters."""

    param_name: str
    param_type: Optional[str] = None
    param_default_value: Optional[str] = None


class ReportFileModel(BaseModel):
    """Model for report file output configuration."""

    file_name: str
    file_format: str  # CSV, XLSX, PDF
    stored_procedure: str


class EmailSettingsModel(BaseModel):
    """Model for email settings."""

    sender: str
    subject: str
    body: str


class EmailRecipientModel(BaseModel):
    """Model for email recipients."""

    email: str
    type: str  # To, Cc, Bcc


# ============================================================================
# REPORT DATA MODELS
# ============================================================================


@dataclass
class ReportConfig:
    """
    Complete report configuration loaded from database.
    Used to pass report settings through the workflow.
    """

    report_id: int
    report_name: str
    stored_procedure: str
    parameters: Dict[str, Any]
    output_files: List[Dict[str, str]]
    email_enabled: bool = False
    encryption_enabled: bool = False
    archive_enabled: bool = False
    ftp_enabled: bool = False
    email_settings: Optional[Dict[str, str]] = None
    recipients: Optional[List[Dict[str, str]]] = None


@dataclass
class QueryResult:
    """
    Result of stored procedure execution.
    Contains the actual data and metadata.
    """

    data: List[Dict[str, Any]]
    row_count: int
    columns: List[str]
    execution_time: str  # ISO format string for JSON serialization

    @classmethod
    def from_raw_data(cls, data: List[Dict[str, Any]]) -> "QueryResult":
        """Create QueryResult from raw data list."""
        columns = list(data[0].keys()) if data else []
        return cls(
            data=data,
            row_count=len(data),
            columns=columns,
            execution_time=datetime.utcnow().isoformat(),
        )


# ============================================================================
# WORKFLOW EXECUTION MODELS
# ============================================================================


class WorkflowInput(BaseModel):
    """Input parameters for the report generation workflow."""

    report_id: int = Field(..., description="ID of the report to generate")
    runtime_parameters: Optional[Dict[str, Any]] = Field(
        default=None, description="Optional parameters to override defaults"
    )
    workflow_config_id: Optional[int] = Field(
        default=None, description="Optional workflow config ID for logging"
    )


class WorkflowResult(BaseModel):
    """Result of workflow execution."""

    success: bool
    report_id: int
    report_name: str
    execution_id: Optional[int] = None
    generated_files: List[str] = Field(default_factory=list)
    row_count: int = 0
    email_sent: bool = False
    archived: bool = False
    execution_time_seconds: float = 0.0
    error: Optional[str] = None


# ============================================================================
# CLI/API REQUEST MODELS
# ============================================================================


class GenerateReportRequest(BaseModel):
    """Request model for generating a report via CLI or API."""

    report_id: int = Field(..., description="Report ID to generate", gt=0)
    report_id_param: Optional[int] = Field(
        default=None,
        description="ReportID parameter for stored procedure",
        alias="ReportID",
    )
    req_id_param: Optional[int] = Field(
        default=None, description="ReqID parameter for stored procedure", alias="ReqID"
    )
    report_column_type: Optional[int] = Field(
        default=None, description="ReportColumnType parameter", alias="ReportColumnType"
    )
    report_date: Optional[str] = Field(
        default=None, description="Report date in YYYY-MM-DD format", alias="ReportDate"
    )

    class Config:
        populate_by_name = True

    def get_runtime_parameters(self) -> Dict[str, Any]:
        """Extract runtime parameters for stored procedure."""
        params = {}
        if self.report_id_param is not None:
            params["ReportID"] = self.report_id_param
        if self.req_id_param is not None:
            params["ReqID"] = self.req_id_param
        if self.report_column_type is not None:
            params["ReportColumnType"] = self.report_column_type
        if self.report_date is not None:
            params["ReportDate"] = self.report_date
        return params


class GenerateReportResponse(BaseModel):
    """Response model for report generation."""

    success: bool
    message: str
    workflow_id: Optional[str] = None
    run_id: Optional[str] = None
    result: Optional[WorkflowResult] = None


# ============================================================================
# FILE GENERATION MODELS
# ============================================================================


@dataclass
class FileGenerationResult:
    """Result of file generation activity."""

    success: bool
    file_paths: List[str]
    file_count: int
    error: Optional[str] = None


# ============================================================================
# LOGGING MODELS
# ============================================================================


@dataclass
class ExecutionLog:
    """Model for workflow execution logging."""

    workflow_id: int
    status: str  # Running, Success, Failed
    started_at: datetime
    finished_at: Optional[datetime] = None
    error_message: Optional[str] = None
