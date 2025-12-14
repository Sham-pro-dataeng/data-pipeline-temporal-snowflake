-- Insert workflow configuration for SMF Daily report
USE IDH
GO

-- Insert or update workflow config for report_id = 1 (SMFDaily)
IF NOT EXISTS (SELECT 1 FROM dbo.workflowconfig WHERE report_id = 1)
BEGIN
    INSERT INTO dbo.workflowconfig 
    (report_id, task_queue, retry_policy, schedule_cron, created_at)
    VALUES 
    (1, N'report-test-queue', N'3xRetry', N'0 7 * * *', GETDATE());
    
    PRINT 'Workflow config created for SMFDaily report';
END
ELSE
BEGIN
    UPDATE dbo.workflowconfig
    SET task_queue = N'report-test-queue',
        retry_policy = N'3xRetry',
        schedule_cron = N'0 7 * * *'
    WHERE report_id = 1;
    
    PRINT 'Workflow config updated for SMFDaily report';
END
GO

-- Verify workflow config
SELECT 
    wc.workflow_id,
    wc.report_id,
    rc.report_name,
    wc.task_queue,
    wc.retry_policy,
    wc.schedule_cron,
    wc.created_at
FROM dbo.workflowconfig wc
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE wc.report_id = 1;

-- View recent execution logs
SELECT TOP 10
    wel.execution_id,
    wel.workflow_id,
    rc.report_name,
    wel.run_status,
    wel.temporal_workflow_id,
    wel.temporal_run_id,
    wel.row_count,
    wel.files_generated,
    wel.error_message,
    wel.started_at,
    wel.finished_at,
    DATEDIFF(SECOND, wel.started_at, wel.finished_at) AS duration_seconds
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
ORDER BY wel.started_at DESC;
