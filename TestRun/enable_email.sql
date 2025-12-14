-- Enable email for SMFDaily report (report_id = 1)
UPDATE dbo.reportconfig
SET enable_email = 1
WHERE report_id = 1;

-- Verify the settings
SELECT 
    rc.report_id,
    rc.report_name,
    rc.enable_email,
    es.sender,
    es.subject,
    COUNT(rr.recipient_id) as recipient_count
FROM dbo.reportconfig rc
LEFT JOIN dbo.reportemailsettings es ON rc.report_id = es.report_id
LEFT JOIN dbo.reportrecipients rr ON rc.report_id = rr.report_id
WHERE rc.report_id = 1
GROUP BY rc.report_id, rc.report_name, rc.enable_email, es.sender, es.subject;

-- Check recipients details
SELECT 
    report_id,
    email,
    type
FROM dbo.reportrecipients
WHERE report_id = 1;
