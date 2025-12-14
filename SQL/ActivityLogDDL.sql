-- Create activity execution log table for tracking individual activity executions
USE IDH
GO

-- Create activity execution log table
IF NOT EXISTS (SELECT * FROM sys.objects WHERE object_id = OBJECT_ID(N'dbo.activityexecutionlog') AND type in (N'U'))
BEGIN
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
    
    PRINT 'Activity execution log table created successfully';
END
ELSE
BEGIN
    PRINT 'Activity execution log table already exists';
END
GO

-- Create indexes for better query performance
IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_ActivityLog_ExecutionId')
BEGIN
    CREATE INDEX IX_ActivityLog_ExecutionId 
    ON dbo.activityexecutionlog(execution_id);
    PRINT 'Index created on execution_id';
END
GO

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_ActivityLog_ActivityName')
BEGIN
    CREATE INDEX IX_ActivityLog_ActivityName 
    ON dbo.activityexecutionlog(activity_name);
    PRINT 'Index created on activity_name';
END
GO

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_ActivityLog_Status')
BEGIN
    CREATE INDEX IX_ActivityLog_Status 
    ON dbo.activityexecutionlog(activity_status);
    PRINT 'Index created on activity_status';
END
GO

IF NOT EXISTS (SELECT * FROM sys.indexes WHERE name = 'IX_ActivityLog_StartedAt')
BEGIN
    CREATE INDEX IX_ActivityLog_StartedAt 
    ON dbo.activityexecutionlog(started_at DESC);
    PRINT 'Index created on started_at';
END
GO

-- Verify table structure
SELECT 
    COLUMN_NAME, 
    DATA_TYPE, 
    IS_NULLABLE,
    CHARACTER_MAXIMUM_LENGTH
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'activityexecutionlog'
ORDER BY ORDINAL_POSITION;
GO
