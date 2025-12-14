-- Query workflow execution history and statistics
USE IDH
GO

-- 1. Recent workflow executions with details
SELECT TOP 20
    wel.execution_id,
    wel.workflow_id,
    rc.report_name,
    wel.run_status,
    wel.temporal_workflow_id,
    wel.row_count,
    wel.files_generated,
    wel.started_at,
    wel.finished_at,
    DATEDIFF(SECOND, wel.started_at, wel.finished_at) AS duration_seconds,
    wel.error_message
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
ORDER BY wel.started_at DESC;

-- 2. Success rate by report
SELECT 
    rc.report_id,
    rc.report_name,
    COUNT(*) AS total_runs,
    SUM(CASE WHEN wel.run_status = 'Success' THEN 1 ELSE 0 END) AS successful_runs,
    SUM(CASE WHEN wel.run_status = 'Failed' THEN 1 ELSE 0 END) AS failed_runs,
    SUM(CASE WHEN wel.run_status = 'Running' THEN 1 ELSE 0 END) AS running_now,
    CAST(SUM(CASE WHEN wel.run_status = 'Success' THEN 1 ELSE 0 END) * 100.0 / COUNT(*) AS DECIMAL(5,2)) AS success_rate_pct,
    SUM(ISNULL(wel.row_count, 0)) AS total_rows_processed,
    SUM(ISNULL(wel.files_generated, 0)) AS total_files_generated
FROM dbo.reportconfig rc
INNER JOIN dbo.workflowconfig wc ON rc.report_id = wc.report_id
LEFT JOIN dbo.workflowexecutionlog wel ON wc.workflow_id = wel.workflow_id
GROUP BY rc.report_id, rc.report_name
ORDER BY rc.report_id;

-- 3. Average execution time by report
SELECT 
    rc.report_id,
    rc.report_name,
    COUNT(*) AS completed_runs,
    AVG(DATEDIFF(SECOND, wel.started_at, wel.finished_at)) AS avg_duration_seconds,
    MIN(DATEDIFF(SECOND, wel.started_at, wel.finished_at)) AS min_duration_seconds,
    MAX(DATEDIFF(SECOND, wel.started_at, wel.finished_at)) AS max_duration_seconds
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE wel.finished_at IS NOT NULL
  AND wel.run_status IN ('Success', 'Failed')
GROUP BY rc.report_id, rc.report_name
ORDER BY rc.report_id;

-- 4. Recent failures with error messages
SELECT TOP 10
    wel.execution_id,
    rc.report_name,
    wel.temporal_workflow_id,
    wel.error_message,
    wel.started_at,
    wel.finished_at
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE wel.run_status = 'Failed'
ORDER BY wel.started_at DESC;

-- 5. Currently running workflows
SELECT 
    wel.execution_id,
    rc.report_name,
    wel.temporal_workflow_id,
    wel.temporal_run_id,
    wel.started_at,
    DATEDIFF(MINUTE, wel.started_at, GETDATE()) AS running_for_minutes
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE wel.run_status = 'Running'
ORDER BY wel.started_at;
