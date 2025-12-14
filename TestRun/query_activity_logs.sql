-- Query activity execution logs
USE IDH
GO

-- 1. Recent activity executions with workflow context
SELECT TOP 50
    ael.activity_execution_id,
    rc.report_name,
    wel.execution_id,
    ael.activity_name,
    ael.activity_status,
    ael.started_at,
    ael.finished_at,
    ael.duration_ms,
    CAST(ael.duration_ms / 1000.0 AS DECIMAL(10,2)) AS duration_seconds,
    ael.retry_attempt,
    ael.error_message
FROM dbo.activityexecutionlog ael
LEFT JOIN dbo.workflowexecutionlog wel ON ael.execution_id = wel.execution_id
LEFT JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
LEFT JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
ORDER BY ael.started_at DESC;

-- 2. Activity execution summary by activity name
SELECT 
    ael.activity_name,
    COUNT(*) AS total_executions,
    SUM(CASE WHEN ael.activity_status = 'Success' THEN 1 ELSE 0 END) AS successful,
    SUM(CASE WHEN ael.activity_status = 'Failed' THEN 1 ELSE 0 END) AS failed,
    SUM(CASE WHEN ael.activity_status = 'Running' THEN 1 ELSE 0 END) AS currently_running,
    AVG(ael.duration_ms) AS avg_duration_ms,
    MIN(ael.duration_ms) AS min_duration_ms,
    MAX(ael.duration_ms) AS max_duration_ms,
    SUM(ael.retry_attempt) AS total_retries
FROM dbo.activityexecutionlog ael
GROUP BY ael.activity_name
ORDER BY total_executions DESC;

-- 3. Activities for a specific workflow execution (replace execution_id)
DECLARE @execution_id INT = 1;  -- Change this

SELECT 
    ael.activity_execution_id,
    ael.activity_name,
    ael.activity_status,
    ael.started_at,
    ael.finished_at,
    ael.duration_ms,
    ael.input_summary,
    ael.output_summary,
    ael.error_message,
    ael.retry_attempt
FROM dbo.activityexecutionlog ael
WHERE ael.execution_id = @execution_id
ORDER BY ael.started_at;

-- 4. Failed activities with error details
SELECT TOP 20
    ael.activity_execution_id,
    rc.report_name,
    ael.activity_name,
    ael.started_at,
    ael.finished_at,
    ael.retry_attempt,
    ael.error_message,
    ael.input_summary
FROM dbo.activityexecutionlog ael
LEFT JOIN dbo.workflowexecutionlog wel ON ael.execution_id = wel.execution_id
LEFT JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
LEFT JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE ael.activity_status = 'Failed'
ORDER BY ael.started_at DESC;

-- 5. Activity execution timeline for a report
SELECT 
    rc.report_name,
    wel.execution_id,
    wel.temporal_workflow_id,
    ael.activity_name,
    ael.activity_status,
    ael.started_at,
    ael.duration_ms,
    ROW_NUMBER() OVER (PARTITION BY wel.execution_id ORDER BY ael.started_at) AS sequence_order
FROM dbo.activityexecutionlog ael
INNER JOIN dbo.workflowexecutionlog wel ON ael.execution_id = wel.execution_id
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE rc.report_id = 1  -- Change to your report_id
ORDER BY wel.started_at DESC, ael.started_at;

-- 6. Currently running activities
SELECT 
    ael.activity_execution_id,
    rc.report_name,
    ael.activity_name,
    ael.started_at,
    DATEDIFF(SECOND, ael.started_at, GETDATE()) AS running_for_seconds,
    ael.input_summary
FROM dbo.activityexecutionlog ael
LEFT JOIN dbo.workflowexecutionlog wel ON ael.execution_id = wel.execution_id
LEFT JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
LEFT JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
WHERE ael.activity_status = 'Running'
ORDER BY ael.started_at;

-- 7. Activity performance comparison
SELECT 
    ael.activity_name,
    COUNT(*) AS executions,
    AVG(CAST(ael.duration_ms AS FLOAT)) / 1000.0 AS avg_seconds,
    MIN(CAST(ael.duration_ms AS FLOAT)) / 1000.0 AS min_seconds,
    MAX(CAST(ael.duration_ms AS FLOAT)) / 1000.0 AS max_seconds,
    STDEV(CAST(ael.duration_ms AS FLOAT)) / 1000.0 AS stddev_seconds
FROM dbo.activityexecutionlog ael
WHERE ael.activity_status = 'Success'
  AND ael.duration_ms IS NOT NULL
GROUP BY ael.activity_name
ORDER BY avg_seconds DESC;

-- 8. Workflow execution with all activity details
SELECT 
    wel.execution_id,
    rc.report_name,
    wel.run_status AS workflow_status,
    wel.started_at AS workflow_started,
    wel.finished_at AS workflow_finished,
    ael.activity_name,
    ael.activity_status,
    ael.started_at AS activity_started,
    ael.finished_at AS activity_finished,
    ael.duration_ms,
    ael.error_message
FROM dbo.workflowexecutionlog wel
INNER JOIN dbo.workflowconfig wc ON wel.workflow_id = wc.workflow_id
INNER JOIN dbo.reportconfig rc ON wc.report_id = rc.report_id
LEFT JOIN dbo.activityexecutionlog ael ON wel.execution_id = ael.execution_id
WHERE wel.execution_id = 1  -- Change to specific execution_id
ORDER BY ael.started_at;
