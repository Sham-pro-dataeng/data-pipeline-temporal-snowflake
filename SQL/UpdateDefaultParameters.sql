-- Update default parameter values for SMF Daily Report
-- These values will be used when no runtime parameters are provided

USE [IDH];
GO

-- Update ReportID default value to 1518
UPDATE dbo.reportparameters
SET param_default_value = '1518'
WHERE report_id = 1 
  AND param_name = 'ReportID';

-- Update ReqID default value to 1  
UPDATE dbo.reportparameters
SET param_default_value = '1'
WHERE report_id = 1 
  AND param_name = 'ReqID';

-- Update ReportColumnType default value to 1
UPDATE dbo.reportparameters
SET param_default_value = '1'
WHERE report_id = 1 
  AND param_name = 'ReportColumnType';

-- Update ReportDate default value to 2025-08-15
UPDATE dbo.reportparameters
SET param_default_value = '2025-08-15'
WHERE report_id = 1 
  AND param_name = 'ReportDate';

-- Verify the updates
SELECT report_id, param_name, param_type, param_default_value
FROM dbo.reportparameters
WHERE report_id = 1
ORDER BY param_name;

GO
