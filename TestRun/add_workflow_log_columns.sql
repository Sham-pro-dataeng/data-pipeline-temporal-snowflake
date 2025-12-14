-- Add columns to workflowexecutionlog for Temporal IDs and metrics
USE IDH
GO

-- Add temporal workflow and run IDs
IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('dbo.workflowexecutionlog') AND name = 'temporal_workflow_id')
BEGIN
    ALTER TABLE dbo.workflowexecutionlog
    ADD temporal_workflow_id NVARCHAR(255) NULL;
END
GO

IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('dbo.workflowexecutionlog') AND name = 'temporal_run_id')
BEGIN
    ALTER TABLE dbo.workflowexecutionlog
    ADD temporal_run_id NVARCHAR(255) NULL;
END
GO

-- Add metrics columns
IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('dbo.workflowexecutionlog') AND name = 'row_count')
BEGIN
    ALTER TABLE dbo.workflowexecutionlog
    ADD row_count INT NULL;
END
GO

IF NOT EXISTS (SELECT * FROM sys.columns WHERE object_id = OBJECT_ID('dbo.workflowexecutionlog') AND name = 'files_generated')
BEGIN
    ALTER TABLE dbo.workflowexecutionlog
    ADD files_generated INT NULL;
END
GO

-- Verify columns
SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE
FROM INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'workflowexecutionlog'
ORDER BY ORDINAL_POSITION;
