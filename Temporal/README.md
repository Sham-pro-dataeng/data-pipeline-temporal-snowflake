# Report Generation Workflow System

Production-grade Temporal workflow system for generating and distributing reports with fault tolerance, scalability, and comprehensive monitoring.

## 🏗️ Architecture

This system uses **Temporal** for workflow orchestration, providing:
- **Fault tolerance**: Automatic retries with exponential backoff
- **Scalability**: Horizontal scaling of workers
- **Durability**: Workflow state persisted across failures
- **Observability**: Built-in monitoring and logging

### Components

```
temporal/
├── config.py           # Configuration management
├── models.py           # SQLAlchemy database models
├── database.py         # Database connection utilities
├── activities.py       # Temporal activities (units of work)
├── workflows.py        # Temporal workflow orchestration
├── worker.py           # Temporal worker process
├── api.py              # FastAPI REST endpoints
├── run_report.py       # CLI for manual execution
├── requirements.txt    # Python dependencies
└── .env                # Environment configuration
```

## 📋 Prerequisites

1. **Python 3.10+**
2. **Temporal Server** (local or cloud)
3. **SQL Server** with the report configuration database
4. **SMTP Server** (for email functionality)

## 🚀 Quick Start

### 1. Install Temporal Server (if running locally)

**Option A: Using Docker (Recommended)**
```powershell
# Download and run Temporal using docker-compose
git clone https://github.com/temporalio/docker-compose.git temporal-docker
cd temporal-docker
docker-compose up -d
```

**Option B: Using Temporal CLI**
```powershell
# Install Temporal CLI
go install go.temporal.io/server/cmd/temporal-server@latest

# Start local Temporal server
temporal-server start-dev
```

Access Temporal Web UI at: http://localhost:8233

### 2. Set Up Python Environment

```powershell
# Navigate to temporal directory
cd "c:\Users\sjahangeer\OneDrive - Apollo Management L.P\Desktop\WorkItems\SMF-NEWFRAMEWORK\temporal"

# Create virtual environment
python -m venv venv

# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Environment

```powershell
# Copy example environment file
copy .env.example .env

# Edit .env with your settings
notepad .env
```

**Required Configuration:**
```ini
# Database - Windows Authentication (recommended)
DB_SERVER=your-sql-server
DB_USE_WINDOWS_AUTH=true

# OR Database - SQL Server Authentication
DB_SERVER=your-sql-server
DB_USE_WINDOWS_AUTH=false
DB_USER=your_username
DB_PASSWORD=your_password

# Temporal
TEMPORAL_HOST=localhost:7233

# Email
SMTP_HOST=smtp.office365.com
SMTP_USERNAME=noreply_DEV@apollo.com
SMTP_PASSWORD=your_smtp_password
```

**Note:** For Windows Authentication setup, see [WINDOWS_AUTH_SETUP.md](WINDOWS_AUTH_SETUP.md)

### 4. Test Database Connection

```powershell
python -c "from database import db_manager; print('Connected!' if db_manager.test_connection() else 'Failed')"
```

### 5. Start the Worker

```powershell
# In terminal 1 - Start the worker
python worker.py
```

The worker processes workflows and activities from the Temporal task queue.

### 6. Start the API (Optional)

```powershell
# In terminal 2 - Start the API server
python api.py
```

API will be available at: http://localhost:8000

## 📖 Usage

### Option 1: CLI (Manual Execution)

#### List Available Reports
```powershell
python run_report.py list
```

#### Execute a Report
```powershell
# Execute report ID 1 and wait for completion
python run_report.py execute 1

# Execute with custom parameters
python run_report.py execute 1 --params '{"StartDate": "2025-01-01", "EndDate": "2025-01-31"}'

# Execute in background (don't wait)
python run_report.py execute 1 --no-wait
```

#### Check Workflow Status
```powershell
python run_report.py status report-workflow-1-20251118-120000
```

#### Cancel a Workflow
```powershell
python run_report.py cancel report-workflow-1-20251118-120000
```

### Option 2: REST API

#### List Reports
```bash
curl http://localhost:8000/api/v1/reports
```

#### Get Report Details
```bash
curl http://localhost:8000/api/v1/reports/1
```

#### Execute Report
```bash
curl -X POST http://localhost:8000/api/v1/reports/execute \
  -H "Content-Type: application/json" \
  -d '{
    "report_id": 1,
    "parameters": {
      "StartDate": "2025-01-01",
      "EndDate": "2025-01-31"
    }
  }'
```

#### Check Workflow Status
```bash
curl http://localhost:8000/api/v1/workflows/{workflow_id}/status
```

#### Get Execution History
```bash
curl http://localhost:8000/api/v1/reports/1/history
```

## 🔧 Configuration

### Report Configuration

Reports are configured in the database tables:

1. **reportconfig** - Main report definition
2. **reportparameters** - Report parameters
3. **reportfiles** - Output file formats
4. **reportemailsettings** - Email configuration
5. **reportrecipients** - Email recipients

### Workflow Configuration

Edit `config.py` or `.env` to customize:

- **Retry policies**: Number of attempts, backoff intervals
- **Timeouts**: Activity and workflow execution limits
- **File storage**: Output, archive, and temp directories
- **Logging**: Log level and format

## 📊 Monitoring

### Temporal Web UI

Access at http://localhost:8233 to:
- View running and completed workflows
- Inspect workflow history and state
- Query workflow execution details
- Monitor activity retries

### API Health Checks

```bash
# Application health
curl http://localhost:8000/health

# Database health
curl http://localhost:8000/health/db
```

### Logs

Structured JSON logging to stdout:
```json
{
  "event": "Workflow started successfully",
  "level": "info",
  "timestamp": "2025-11-18T12:00:00Z",
  "report_id": 1,
  "workflow_id": "report-workflow-1-20251118-120000"
}
```

## 🏭 Production Deployment

### 1. Environment Setup

- Use managed Temporal Cloud or self-hosted Temporal cluster
- Configure TLS/SSL for all connections
- Use secrets manager for sensitive credentials
- Set up monitoring and alerting

### 2. Worker Deployment

```powershell
# Run as Windows Service or in container
python worker.py
```

**Scaling**: Deploy multiple worker instances for load distribution

### 3. API Deployment

```powershell
# Production mode
uvicorn api:app --host 0.0.0.0 --port 8000 --workers 4
```

**Best Practices**:
- Use reverse proxy (nginx/IIS)
- Enable HTTPS
- Implement rate limiting
- Add authentication/authorization

### 4. Scheduled Reports

Configure scheduled reports in `reportconfig.schedule_cron`:

```sql
UPDATE reportconfig 
SET schedule_cron = '0 7 * * *'  -- Daily at 7 AM
WHERE report_id = 1;
```

Use Temporal's Schedule feature or external scheduler (e.g., Windows Task Scheduler) to trigger workflows.

## 🛡️ Error Handling

### Automatic Retries

Activities automatically retry on failure with exponential backoff:
- Initial interval: 1-2 seconds
- Maximum interval: 10-30 seconds
- Maximum attempts: 2-3
- Backoff coefficient: 2.0x

### Failure Scenarios

1. **Database connection failure**: Activity retries automatically
2. **Email send failure**: Workflow continues (non-critical)
3. **File generation failure**: Workflow fails, retry manually
4. **Timeout**: Configurable per activity

### Error Logging

All errors logged to:
- Temporal workflow history
- Application logs (stdout/stderr)
- Database execution log table

## 🔐 Security

- **Database**: Encrypted connections, credential management
- **Email**: TLS encryption for SMTP
- **Files**: Optional encryption at rest
- **API**: Add authentication middleware (JWT/OAuth)
- **Secrets**: Use environment variables, never commit credentials

## 📁 Output Files

Generated files stored in:
- **Output**: `./output/` (configurable via `OUTPUT_DIR`)
- **Archive**: `./archive/` (configurable via `ARCHIVE_DIR`)

File naming format: `{report_name}_{timestamp}.{format}`

Example: `daily_smf_20251118_120000.xlsx`

## 🧪 Testing

```powershell
# Test database connection
python -c "from database import db_manager; db_manager.test_connection()"

# Test with sample report
python run_report.py execute 1 --params '{"ReportDate": "2025-11-18"}'
```

## 🐛 Troubleshooting

### Issue: Worker not connecting to Temporal

**Solution**: Verify Temporal server is running and `TEMPORAL_HOST` is correct

```powershell
# Test connection
curl http://localhost:7233/api/v1/namespaces
```

### Issue: Database connection failed

**Solution**: Check connection string and firewall rules

```powershell
# Test with sqlcmd
sqlcmd -S your-server.database.windows.net -U username -P password -d IDH -Q "SELECT 1"
```

### Issue: Email not sending

**Solution**: Verify SMTP settings and credentials

```powershell
# Check SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD in .env
```

## 📚 Additional Resources

- [Temporal Documentation](https://docs.temporal.io/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [SQLAlchemy Documentation](https://docs.sqlalchemy.org/)

## 🤝 Support

For issues or questions, contact the development team.

## 📝 License

Internal use only - Apollo Management L.P.
