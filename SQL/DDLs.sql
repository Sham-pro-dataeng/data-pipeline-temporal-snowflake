-- =====================
-- Dynamic Report Framework DDL - MSSQL
-- =====================
USE IDH
GO
CREATE TABLE dbo.reportconfig (
    report_id INT IDENTITY(1,1) PRIMARY KEY,
    report_name NVARCHAR(255) NOT NULL,
    is_active BIT NOT NULL DEFAULT 1,
    schedule_cron NVARCHAR(100),
    enable_email BIT DEFAULT 0,
    enable_encryption BIT DEFAULT 0,
    enable_archive BIT DEFAULT 0,
    enable_ftp BIT DEFAULT 0,
    created_at DATETIME DEFAULT GETDATE(),
    updated_at DATETIME DEFAULT GETDATE()
);

CREATE TABLE dbo.reportparameters (
    parameter_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    param_name NVARCHAR(100) NOT NULL,
    param_type NVARCHAR(50),
    param_default_value NVARCHAR(255),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (report_id) REFERENCES reportconfig(report_id) ON DELETE CASCADE
);

CREATE TABLE dbo.reportemailsettings (
    email_setting_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    sender NVARCHAR(255),
    subject NVARCHAR(255),
    body NVARCHAR(MAX),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (report_id) REFERENCES reportconfig(report_id) ON DELETE CASCADE
);

CREATE TABLE dbo.reportrecipients (
    recipient_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    email NVARCHAR(255) NOT NULL,
    type NVARCHAR(10) CHECK (type IN ('To','Cc','Bcc')),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (report_id) REFERENCES reportconfig(report_id) ON DELETE CASCADE
);

CREATE TABLE dbo.reportfiles (
    file_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    file_name NVARCHAR(255) NOT NULL,
    file_format NVARCHAR(20) CHECK (file_format IN ('CSV','XLSX','PDF')),
    stored_procedure NVARCHAR(255),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (report_id) REFERENCES reportconfig(report_id) ON DELETE CASCADE
);

CREATE TABLE dbo.ftpprofiles (
    ftp_profile_id INT IDENTITY(1,1) PRIMARY KEY,
    profile_name NVARCHAR(100) NOT NULL,
    server_url NVARCHAR(255) NOT NULL,
    username NVARCHAR(100),
    password NVARCHAR(100),
    port INT,
    use_ftps BIT DEFAULT 0,
    created_at DATETIME DEFAULT GETDATE()
);

CREATE TABLE dbo.workflowconfig (
    workflow_id INT IDENTITY(1,1) PRIMARY KEY,
    report_id INT NOT NULL,
    task_queue NVARCHAR(100),
    retry_policy NVARCHAR(100),
    schedule_cron NVARCHAR(100),
    created_at DATETIME DEFAULT GETDATE(),
    FOREIGN KEY (report_id) REFERENCES reportconfig(report_id) ON DELETE CASCADE
);

CREATE TABLE dbo.workflowexecutionlog (
    execution_id INT IDENTITY(1,1) PRIMARY KEY,
    workflow_id INT,
    run_status NVARCHAR(20),
    error_message NVARCHAR(MAX),
    started_at DATETIME,
    finished_at DATETIME,
    FOREIGN KEY (workflow_id) REFERENCES workflowconfig(workflow_id) ON DELETE CASCADE
);

CREATE TABLE dbo.activityexecutionlog (
        activity_execution_id INT IDENTITY(1,1) PRIMARY KEY,
        execution_id INT NULL,  -- Links to workflowexecutionlog
        activity_name NVARCHAR(100) NOT NULL,
        activity_status NVARCHAR(50) NOT NULL,  -- Running, Success, Failed
        started_at DATETIME NOT NULL DEFAULT GETDATE(),
        finished_at DATETIME NULL,
        duration_ms INT NULL,
        input_summary NVARCHAR(MAX) NULL,
        output_summary NVARCHAR(MAX) NULL,
        error_message NVARCHAR(MAX) NULL,
        retry_attempt INT DEFAULT 0,
        CONSTRAINT FK_ActivityLog_WorkflowExecution 
            FOREIGN KEY (execution_id) REFERENCES dbo.workflowexecutionlog(execution_id)
    );


-- View all records in reportconfig
SELECT * FROM dbo.reportconfig;

-- View all report parameters
SELECT * FROM dbo.reportparameters;

-- View all report email settings
SELECT * FROM dbo.reportemailsettings;

-- View all report recipients
SELECT * FROM dbo.reportrecipients;

-- View all report file output definitions
SELECT * FROM dbo.reportfiles;

-- View all FTP connection profiles
SELECT * FROM dbo.ftpprofiles;

-- View all workflow configurations
SELECT * FROM dbo.workflowconfig;

-- View workflow execution/audit log
SELECT * FROM dbo.workflowexecutionlog;

