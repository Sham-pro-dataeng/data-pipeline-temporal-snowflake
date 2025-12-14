# Quick Start Guide

## Installation Steps

### 1. Install Dependencies
```powershell
# Navigate to temporal directory
cd temporal

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1

# Install packages
pip install -r requirements.txt
```

### 2. Configure Environment
```powershell
# Copy and edit configuration
copy .env.example .env
notepad .env
```

Update these critical settings:
- `DB_SERVER`, `DB_USER`, `DB_PASSWORD`
- `TEMPORAL_HOST` (default: localhost:7233)
- `SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`

### 3. Start Temporal Server
```powershell
# Using Docker (recommended)
docker-compose -f temporal-docker/docker-compose.yml up -d

# OR using CLI
temporal-server start-dev
```

### 4. Validate Setup
```powershell
python setup_check.py
```

### 5. Start Services
```powershell
# Terminal 1: Start worker
python worker.py

# Terminal 2: Start API (optional)
python api.py
```

## First Report Execution

```powershell
# List available reports
python run_report.py list

# Execute a report
python run_report.py execute 1
```

## Access Points

- **Temporal UI**: http://localhost:8233
- **API Documentation**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/health

## Common Commands

```powershell
# Check workflow status
python run_report.py status <workflow-id>

# Cancel workflow
python run_report.py cancel <workflow-id>

# Execute with parameters
python run_report.py execute 1 --params '{"StartDate":"2025-01-01"}'
```

## Troubleshooting

**Issue**: Cannot connect to Temporal
- Verify Temporal server is running: `docker ps` or check process
- Check `TEMPORAL_HOST` in .env

**Issue**: Database connection failed
- Verify SQL Server credentials
- Check firewall rules
- Test with: `sqlcmd -S <server> -U <user> -P <password>`

**Issue**: Worker not processing
- Ensure task queue name matches in config
- Check worker logs for errors
- Verify Temporal server connection

## Next Steps

1. Configure your reports in the database
2. Set up scheduled executions
3. Configure email recipients
4. Test with sample data
5. Deploy to production

For detailed documentation, see README.md
