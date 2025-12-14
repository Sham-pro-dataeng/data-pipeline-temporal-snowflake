# Report Config API

Simple FastAPI application to manage report configurations via REST API.

## Setup

1. Install dependencies:
```powershell
pip install -r requirements.txt
```

2. Start the API:
```powershell
python main.py
```

Or use the batch file:
```powershell
start_api.bat
```

The API will be available at: `http://localhost:8000`

## API Endpoints

### 1. List All Reports
```
GET http://localhost:8000/reports
```

**Response:**
```json
[
  {
    "report_id": 1,
    "report_name": "SMFDaily",
    "is_active": true,
    "enable_email": true,
    "enable_encryption": true,
    "enable_archive": true,
    "enable_ftp": false
  }
]
```

### 2. Get Specific Report
```
GET http://localhost:8000/reports/1
```

**Response:**
```json
{
  "report_id": 1,
  "report_name": "SMFDaily",
  "is_active": true,
  "enable_email": true,
  "enable_encryption": true,
  "enable_archive": true,
  "enable_ftp": false
}
```

### 3. Update Report Configuration
```
PUT http://localhost:8000/reports/1
Content-Type: application/json

{
  "enable_email": false,
  "enable_encryption": true
}
```

**Response:**
```json
{
  "report_id": 1,
  "report_name": "SMFDaily",
  "is_active": true,
  "enable_email": false,
  "enable_encryption": true,
  "enable_archive": true,
  "enable_ftp": false
}
```

## Usage Examples

### Using PowerShell

**List all reports:**
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/reports" -Method Get
```

**Get specific report:**
```powershell
Invoke-RestMethod -Uri "http://localhost:8000/reports/1" -Method Get
```

**Update report config:**
```powershell
$body = @{
    enable_email = $true
    enable_encryption = $false
    enable_archive = $true
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://localhost:8000/reports/1" -Method Put -Body $body -ContentType "application/json"
```

### Using cURL

**List all reports:**
```bash
curl http://localhost:8000/reports
```

**Get specific report:**
```bash
curl http://localhost:8000/reports/1
```

**Update report config:**
```bash
curl -X PUT http://localhost:8000/reports/1 \
  -H "Content-Type: application/json" \
  -d '{"enable_email": true, "enable_encryption": false}'
```

### Using Python

```python
import requests

# List all reports
response = requests.get("http://localhost:8000/reports")
print(response.json())

# Get specific report
response = requests.get("http://localhost:8000/reports/1")
print(response.json())

# Update report config
data = {
    "enable_email": True,
    "enable_encryption": False,
    "enable_archive": True
}
response = requests.put("http://localhost:8000/reports/1", json=data)
print(response.json())
```

## Interactive Documentation

FastAPI automatically generates interactive API documentation:

- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

You can test all endpoints directly from the browser using Swagger UI.

## Update Fields

All fields are optional in the update request. Only provide the fields you want to change:

- `is_active` - Enable/disable the report (master switch)
- `enable_email` - Enable/disable email sending
- `enable_encryption` - Enable/disable file encryption
- `enable_archive` - Enable/disable file archiving
- `enable_ftp` - Enable/disable FTP upload

## Error Handling

- `404` - Report not found
- `400` - Bad request (no fields to update)
- `500` - Database error

## Database Connection

The API uses Windows Authentication to connect to:
- Server: `AAM-SQL01-DEV`
- Database: `IDH`
- Driver: `ODBC Driver 17 for SQL Server`

To change connection settings, edit the constants at the top of `main.py`.
