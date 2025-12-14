# CSV Report Generator - Temporal Workflow

A basic, scalable solution for generating CSV reports from SQL Server stored procedures using Temporal workflows.

## Features

- **Temporal Workflow Engine**: Reliable, fault-tolerant workflow execution
- **Windows Authentication**: Native SQL Server authentication support
- **CLI Interface**: Simple command-line tool to trigger report generation
- **Configuration-Driven**: All reports configured in database tables
- **CSV Output**: Generate CSV files from stored procedure results

## Prerequisites

1. **Temporal Server** running on `localhost:7233`
2. **SQL Server** with Windows Authentication access
3. **Python 3.9+**
4. **ODBC Driver 17 for SQL Server**

## Setup

### 1. Install Dependencies

```powershell
pip install -r requirements.txt
```

### 2. Configure Environment

Edit `.env` file with your settings:

```env
# Database Configuration
DB_SERVER=AAM-SQL01-DEV
DB_NAME=IDH
DB_PORT=1433
DB_USE_WINDOWS_AUTH=true

# Temporal Configuration
TEMPORAL_HOST=localhost:7233
TEMPORAL_NAMESPACE=default
TEMPORAL_TASK_QUEUE=report-test-queue

# File Output
OUTPUT_DIR=./output
```

### 3. Database Setup

Ensure your database has the required tables and data:
- `dbo.reportconfig` - Report configurations
- `dbo.reportparameters` - Parameter definitions
- `dbo.reportfiles` - Output file configurations

Reference: `../SQL/DDLs.sql` and `../SQL/DMLs.sql`

## Usage

### Step 1: Start Temporal Server

Ensure Temporal server is running:

```powershell
temporal server start-dev
```

### Step 2: Start the Worker

Open a terminal and run:

```powershell
python worker.py
```

Keep this running. You should see:
```
Worker started successfully
```

### Step 3: Trigger Report Generation

Open another terminal and run:

```powershell
# Basic usage - uses default parameters from database
python cli_trigger.py --report-id 1

# With custom parameters
python cli_trigger.py --report-id 1 --report-id-param 100 --report-date 2025-11-19
```

### CLI Options

```
--report-id              (Required) Report configuration ID
--report-id-param        (Optional) ReportID parameter for stored procedure
--req-id                 (Optional) ReqID parameter
--report-column-type     (Optional) ReportColumnType parameter
--report-date           (Optional) Report date (YYYY-MM-DD format)
```

## Example: SMF Daily Report

Based on your database configuration:

```powershell
# Generate SMF Daily report (report_id=1)
python cli_trigger.py --report-id 1 --report-date 2025-11-19
```

This will:
1. Fetch report configuration from database (report_id=1)
2. Execute stored procedure `crpt.pGetClientSMFExtract`
3. Generate CSV file in `./output/` directory
4. Return execution summary with file path and row count

## Output

Generated CSV files are stored in the `./output` directory with timestamps:

```
output/
  daily_smf_20251119_143025.csv
```

## Project Structure

```
TestRun/
├── .env                    # Environment configuration
├── config.py              # Settings management
├── database.py            # Database connection utilities
├── models.py              # Data models
├── activities.py          # Temporal activities
├── workflows.py           # Temporal workflows
├── worker.py              # Temporal worker (run this)
├── cli_trigger.py         # CLI tool (run this to trigger)
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

## Architecture

### Components

1. **Activities** (`activities.py`)
   - `fetch_report_config` - Load report configuration from database
   - `execute_report_query` - Execute stored procedure
   - `generate_csv_file` - Create CSV output files

2. **Workflow** (`workflows.py`)
   - `GenerateCSVReportWorkflow` - Orchestrates the 3 activities

3. **Worker** (`worker.py`)
   - Runs activities and workflows
   - Must be running before triggering workflows

4. **CLI** (`cli_trigger.py`)
   - Command-line interface to trigger workflows
   - Waits for results and displays output

### Data Flow

```
CLI Trigger → Temporal Server → Worker → Activities → Database
                                              ↓
                                         CSV Files
```

## Troubleshooting

### Worker won't start

- Check Temporal server is running: `temporal server start-dev`
- Verify `TEMPORAL_HOST` in `.env`

### Database connection fails

- Verify Windows Authentication is working
- Check SQL Server name and database name in `.env`
- Ensure ODBC Driver 17 is installed

### No data in CSV

- Check stored procedure parameters
- Verify report configuration in database
- Review worker logs for errors

## Next Steps

This is a basic version. Future enhancements can include:

- Email delivery
- File encryption
- Archive/FTP upload
- Scheduled execution
- FastAPI integration
- Excel/PDF output formats

## Support

Review logs in the worker terminal for detailed execution information.
