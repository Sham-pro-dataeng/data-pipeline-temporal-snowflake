-- ============================
-- Safe Drop: Check and Drop Each Table
-- ============================
USE IDH
GO

IF OBJECT_ID(N'dbo.workflowexecutionlog', N'U') IS NOT NULL
    DROP TABLE dbo.workflowexecutionlog;

IF OBJECT_ID(N'dbo.workflowconfig', N'U') IS NOT NULL
    DROP TABLE dbo.workflowconfig;

IF OBJECT_ID(N'dbo.ftpprofiles', N'U') IS NOT NULL
    DROP TABLE dbo.ftpprofiles;

IF OBJECT_ID(N'dbo.reportfiles', N'U') IS NOT NULL
    DROP TABLE dbo.reportfiles;

IF OBJECT_ID(N'dbo.reportrecipients', N'U') IS NOT NULL
    DROP TABLE dbo.reportrecipients;

IF OBJECT_ID(N'dbo.reportemailsettings', N'U') IS NOT NULL
    DROP TABLE dbo.reportemailsettings;

IF OBJECT_ID(N'dbo.reportparameters', N'U') IS NOT NULL
    DROP TABLE dbo.reportparameters;

IF OBJECT_ID(N'dbo.reportconfig', N'U') IS NOT NULL
    DROP TABLE dbo.reportconfig;
