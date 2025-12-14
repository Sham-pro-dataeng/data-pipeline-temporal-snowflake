-- ============================
-- Mocked-up Data Insert Scripts
/*
	In this setup:	
	The primary report ("Daily Sales") is active and scheduled daily at 7am.	
	There are three parameters for filtering (two dates, one region).	
	Email settings and three recipients (one in each role).	
	Two output files (CSV and XLSX).	
	Two FTP profiles (for delivery and archiving).	
	A workflow configuration and history log, including both a successful and a failed execution.	
	Adjust report_id, workflow_id if your database assigns different identity values after insert.
*/
-- ============================

-- reportconfig (Main report definition)
INSERT INTO reportconfig 
(report_name, is_active, schedule_cron, enable_email, enable_encryption, enable_archive, enable_ftp, created_at, updated_at)
VALUES
(N'Daily Sales', 1, N'0 7 * * *', 1, 1, 0, 1, GETDATE(), GETDATE());

-- reportparameters (Report parameters for Daily Sales)
INSERT INTO reportparameters 
(report_id, param_name, param_type, param_default_value, created_at)
VALUES
(1, N'StartDate', N'DATE', N'2025-11-01', GETDATE()),
(1, N'EndDate', N'DATE', N'2025-11-01', GETDATE()),
(1, N'Region', N'STRING', N'West', GETDATE());

-- reportemailsettings (Email settings for the report)
INSERT INTO reportemailsettings 
(report_id, sender, subject, body, created_at)
VALUES
(1, N'reports@company.com', N'Daily Sales Report', N'Attached is your daily sales summary.', GETDATE());

-- reportrecipients (Sending report to relevant recipients)
INSERT INTO reportrecipients
(report_id, email, type, created_at)
VALUES
(1, N'alice@company.com', N'To', GETDATE()),
(1, N'bob@company.com', N'Cc', GETDATE()),
(1, N'sales_mgr@company.com', N'Bcc', GETDATE());

-- reportfiles (Output file definitions)
INSERT INTO reportfiles 
(report_id, file_name, file_format, stored_procedure, created_at)
VALUES
(1, N'daily_sales_2025_11_01.csv', N'CSV', N'usp_GenerateDailySales', GETDATE()),
(1, N'daily_sales_2025_11_01.xlsx', N'XLSX', N'usp_GenerateDailySales', GETDATE());

-- ftpprofiles (FTP connection profiles for delivery)
INSERT INTO ftpprofiles
(profile_name, server_url, username, password, port, use_ftps, created_at)
VALUES
(N'SalesFTP', N'ftp://sales.company.com', N'ftpuser', N'Secret123', 21, 1, GETDATE()),
(N'ArchiveFTP', N'ftp://archive.company.com', N'archiveuser', N'Archive456', 21, 0, GETDATE());

-- workflowconfig (Orchestration for Daily Sales report)
INSERT INTO workflowconfig
(report_id, task_queue, retry_policy, schedule_cron, created_at)
VALUES
(1, N'daily-sales-queue', N'3xRetry', N'0 7 * * *', GETDATE());

-- workflowexecutionlog (Execution log for workflow, history/audit)
INSERT INTO workflowexecutionlog
(workflow_id, run_status, error_message, started_at, finished_at)
VALUES
(1, N'Success', NULL, DATEADD(MINUTE, -10, GETDATE()), GETDATE()),
(1, N'Failed', N'FTP timeout', DATEADD(DAY, -1, GETDATE()), DATEADD(DAY, -1, DATEADD(MINUTE, 10, GETDATE())));



-----------------------------------------------------------------------SMF-------------------------------
INSERT INTO dbo.reportconfig(report_name
                       , is_active
					   , schedule_cron
					   , enable_email
					   , enable_encryption
					   , enable_archive
					   , enable_ftp
					   , created_at
					   , updated_at)
            VALUES(N'SMFDaily'
			      , 1
				  , N'* * * * *'
				  , 1
				  , 0
				  , 0
				  , 0
				  , GETDATE()
				  , GETDATE()
				  );
SELECT * FROM dbo.reportconfig;
INSERT INTO dbo.reportparameters(report_id
                           , param_name
						   , param_type
						   , param_default_value
						   , created_at)
            VALUES
					(1, N'ReportID', N'INT', N'NULL', GETDATE()),
					(1, N'ReqID', N'INT', N'NULL', GETDATE()),
					(1, N'ReportColumnType', N'INT', N'NULL', GETDATE()),
					(1, N'ReportDate', N'DATE', N'NULL', GETDATE());
SELECT * FROM dbo.reportparameters;
--DELETE  FROM dbo.reportparameters;
INSERT INTO dbo.reportemailsettings(report_id, sender, subject, body, created_at)
	VALUES(1
	      , N'noreply_DEV@apollo.com'
		  , N'SMF DAILY REPORT'
		  , N'Attached is your daily SMF Report.'
		  , GETDATE()
		  );
SELECT * FROM dbo.reportemailsettings;

INSERT INTO dbo.reportrecipients(report_id, email, type, created_at)
	VALUES
		(1, N'sjahangeer@apollo-advisors.com', N'To', GETDATE()),
		(1, N'rpillai@apollo-advisors.com', N'Cc', GETDATE()),
		(1, N'sjoseph@apollo-advisors.com', N'Bcc', GETDATE());

SELECT * FROM  dbo.reportrecipients;

INSERT INTO dbo.reportfiles(report_id, file_name, file_format, stored_procedure, created_at)
VALUES
	(1, N'daily_smf.csv', N'CSV', N'crpt.pGetClientSMFExtract', GETDATE()),
	(1, N'daily_smf.xlsx', N'XLSX', N'crpt.pGetClientSMFExtract', GETDATE());

SELECT * FROM  dbo.reportfiles;

/* --Hold on these
INSERT INTO dbo.ftpprofiles(profile_name, server_url, username, password, port, use_ftps, created_at)
VALUES
	(N'SalesFTP', N'ftp://sales.company.com', N'ftpuser', N'Secret123', 21, 1, GETDATE()),
	(N'ArchiveFTP', N'ftp://archive.company.com', N'archiveuser', N'Archive456', 21, 0, GETDATE());

INSERT INTO dbo.workflowconfig(report_id, task_queue, retry_policy, schedule_cron, created_at)
VALUES
	(1, N'daily-sales-queue', N'3xRetry', N'0 7 * * *', GETDATE());

INSERT INTO dbo.workflowexecutionlog(workflow_id, run_status, error_message, started_at, finished_at)
VALUES
	(1, N'Success', NULL, DATEADD(MINUTE, -10, GETDATE()), GETDATE()),
	(1, N'Failed', N'FTP timeout', DATEADD(DAY, -1, GETDATE()), DATEADD(DAY, -1, DATEADD(MINUTE, 10, GETDATE())));
*/