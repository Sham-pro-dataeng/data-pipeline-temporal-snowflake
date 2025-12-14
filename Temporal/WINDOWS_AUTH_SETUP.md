# Windows Authentication Setup Guide

## Overview

The system now supports **Windows Authentication** for SQL Server connections, which is recommended for on-premise deployments.

## Configuration

### Option 1: Windows Authentication (Recommended)

Edit your `.env` file:

```ini
# Database Configuration
DB_SERVER=your-sql-server-name
DB_NAME=IDH
DB_PORT=1433
DB_USE_WINDOWS_AUTH=true
DB_TRUST_SERVER_CERTIFICATE=false

# Leave these blank when using Windows Authentication
DB_USER=
DB_PASSWORD=
```

**How it works:**
- Uses the current Windows user's credentials
- No need to store usernames/passwords in configuration
- More secure for domain-joined machines
- Connection string includes `Trusted_Connection=yes`

### Option 2: SQL Server Authentication

Edit your `.env` file:

```ini
# Database Configuration
DB_SERVER=your-sql-server-name
DB_NAME=IDH
DB_PORT=1433
DB_USE_WINDOWS_AUTH=false
DB_TRUST_SERVER_CERTIFICATE=false

# Required for SQL Authentication
DB_USER=your_sql_username
DB_PASSWORD=your_sql_password
```

## Testing the Connection

```powershell
# Activate virtual environment
.\venv\Scripts\Activate.ps1

# Test database connection
python -c "from database import db_manager; print('Connected!' if db_manager.test_connection() else 'Failed')"
```

## Connection String Examples

### Windows Authentication
```
DRIVER={ODBC Driver 17 for SQL Server};
SERVER=localhost,1433;
DATABASE=IDH;
Trusted_Connection=yes;
Connection Timeout=30;
Encrypt=yes;
TrustServerCertificate=no;
```

### SQL Authentication
```
DRIVER={ODBC Driver 17 for SQL Server};
SERVER=localhost,1433;
DATABASE=IDH;
UID=sa;
PWD=YourPassword;
Connection Timeout=30;
Encrypt=yes;
TrustServerCertificate=no;
```

## Troubleshooting

### Issue: "Login failed for user"

**Solution:** Ensure the Windows user running the application has access to the SQL Server database.

```sql
-- Grant access to Windows user
USE IDH;
CREATE USER [DOMAIN\Username] FROM LOGIN [DOMAIN\Username];
ALTER ROLE db_datareader ADD MEMBER [DOMAIN\Username];
ALTER ROLE db_datawriter ADD MEMBER [DOMAIN\Username];
GRANT EXECUTE TO [DOMAIN\Username];
```

### Issue: "SQL Server does not exist or access denied"

**Solution:** Check:
1. SQL Server name is correct
2. SQL Server is running
3. Windows Firewall allows port 1433
4. SQL Server is configured to allow Windows Authentication

### Issue: "SSL Provider: The certificate chain was issued by an authority that is not trusted"

**Solution:** Set `DB_TRUST_SERVER_CERTIFICATE=true` in `.env` (for development/testing only)

## Security Best Practices

✅ **For Production:**
- Use Windows Authentication when possible
- Enable encryption (`Encrypt=yes`)
- Use valid SSL certificates (`TrustServerCertificate=no`)
- Grant minimum required permissions

✅ **For Development:**
- Can use `TrustServerCertificate=yes` for self-signed certificates
- Still recommended to use Windows Authentication

## Running as a Service

When running the worker or API as a Windows Service:

1. The service must run under a domain account (not Local System)
2. The account must have SQL Server access
3. Configure the service to run as the appropriate user

```powershell
# Create service with specific user
sc.exe create TemporalWorker binPath= "C:\path\to\python.exe C:\path\to\worker.py" obj= "DOMAIN\Username" password= "password"
```

## Additional Settings

### Trust Server Certificate

For development with self-signed certificates:

```ini
DB_TRUST_SERVER_CERTIFICATE=true
```

### Connection Timeout

Adjust timeout for slow networks:

```ini
DB_CONNECTION_TIMEOUT=60
```

### Custom Driver

If using a different ODBC driver:

```ini
DB_DRIVER=ODBC Driver 18 for SQL Server
```

## Verification

Run the setup check to verify configuration:

```powershell
python setup_check.py
```

This will validate:
- ✅ Configuration file exists
- ✅ Windows Authentication settings
- ✅ Database connectivity
- ✅ SQL Server access permissions
