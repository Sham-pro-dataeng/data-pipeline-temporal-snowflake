# System Architecture

## Overview

The Report Generation Workflow System is built using **Temporal** for orchestration, providing enterprise-grade reliability and scalability.

```
┌─────────────────────────────────────────────────────────────────┐
│                         CLIENT LAYER                             │
├─────────────────────────────────────────────────────────────────┤
│  CLI (run_report.py)  │  FastAPI REST API  │  Scheduled Tasks   │
└────────────┬────────────────────┬────────────────────┬──────────┘
             │                    │                    │
             └────────────────────┴────────────────────┘
                                  │
┌─────────────────────────────────▼─────────────────────────────────┐
│                        TEMPORAL SERVER                             │
│  ┌──────────────────────────────────────────────────────────────┐ │
│  │              Workflow Orchestration Layer                     │ │
│  │  - Workflow State Management                                  │ │
│  │  - Activity Scheduling & Retry Logic                          │ │
│  │  - Event History & Audit Trail                                │ │
│  └──────────────────────────────────────────────────────────────┘ │
└────────────┬───────────────────────────────────────────────────────┘
             │
┌────────────▼───────────────────────────────────────────────────────┐
│                      TEMPORAL WORKER(S)                             │
│  ┌──────────────────────────────────────────────────────────────┐  │
│  │  ReportGenerationWorkflow                                     │  │
│  │  ├─ fetch_report_config()                                     │  │
│  │  ├─ execute_report_query()                                    │  │
│  │  ├─ generate_report_files()                                   │  │
│  │  ├─ send_report_email()                                       │  │
│  │  ├─ archive_report_files()                                    │  │
│  │  └─ log_workflow_execution()                                  │  │
│  └──────────────────────────────────────────────────────────────┘  │
└────┬─────────────────┬──────────────────┬──────────────────────────┘
     │                 │                  │
     │                 │                  │
┌────▼──────┐   ┌──────▼──────┐   ┌──────▼──────┐
│  SQL      │   │  File       │   │  SMTP       │
│  Server   │   │  Storage    │   │  Server     │
│  (IDH)    │   │  (Local)    │   │  (Email)    │
└───────────┘   └─────────────┘   └─────────────┘
```

## Component Details

### 1. Client Layer

**CLI (run_report.py)**
- Manual workflow execution
- Status monitoring
- Report listing
- Workflow cancellation

**FastAPI REST API (api.py)**
- RESTful endpoints for workflow management
- Health checks and monitoring
- Execution history queries
- Swagger/OpenAPI documentation

**Scheduled Tasks**
- Windows Task Scheduler integration
- Cron-based scheduling
- Temporal Schedule API

### 2. Temporal Server

**Core Functions:**
- Workflow state persistence
- Event sourcing and history
- Activity retry orchestration
- Distributed task queue management
- Workflow versioning

**Key Features:**
- High availability
- Horizontal scalability
- Multi-tenancy support
- Built-in monitoring

### 3. Worker Layer

**Worker Process (worker.py)**
- Polls task queue for work
- Executes workflows and activities
- Multiple workers for load distribution
- Automatic heartbeating

**Workflow (workflows.py)**
- Orchestrates activity sequence
- Handles errors and retries
- Maintains workflow state
- Supports queries and signals

**Activities (activities.py)**
- `fetch_report_config`: Database query for config
- `execute_report_query`: Stored procedure execution
- `generate_report_files`: CSV/XLSX/PDF generation
- `send_report_email`: Email with attachments
- `archive_report_files`: File archival
- `log_workflow_execution`: Audit logging

### 4. Data Layer

**SQL Server Database**
- Report configurations
- Workflow execution logs
- Email settings and recipients
- FTP profiles

**File Storage**
- Generated report files (output/)
- Archived reports (archive/)
- Temporary files (temp/)

**SMTP Server**
- Email delivery
- TLS encryption
- Authentication

## Data Flow

### Workflow Execution Flow

```
1. CLIENT REQUEST
   ↓
2. TEMPORAL SERVER
   - Creates workflow instance
   - Assigns to task queue
   ↓
3. WORKER POLLS QUEUE
   - Picks up workflow task
   ↓
4. FETCH CONFIGURATION
   - Query: reportconfig, parameters, files, email settings
   - From: SQL Server (dbo schema)
   ↓
5. EXECUTE REPORT QUERY
   - Execute: Stored procedure (e.g., crpt.pGetClientSMFExtract)
   - Parameters: Runtime or default values
   - Returns: Result set (rows)
   ↓
6. GENERATE FILES
   - Convert: DataFrame to CSV/XLSX/PDF
   - Save: output/{report_name}_{timestamp}.{format}
   ↓
7. SEND EMAIL (if enabled)
   - Attach: Generated files
   - Send: To/Cc/Bcc recipients
   - Via: SMTP server
   ↓
8. ARCHIVE FILES (if enabled)
   - Copy: output/ → archive/
   ↓
9. LOG EXECUTION
   - Insert: workflowexecutionlog
   - Status: Success/Failed
   - Metadata: timestamps, errors
   ↓
10. RETURN RESULT
    - To: Client (CLI/API)
    - Contains: Files, status, metrics
```

## Retry and Error Handling

### Activity Retry Policy

```
Activity Type          Initial    Max         Max        Backoff
                      Interval   Interval    Attempts   Coefficient
─────────────────────────────────────────────────────────────────
fetch_report_config    1s         10s         3          2.0x
execute_report_query   2s         30s         3          2.0x
generate_report_files  2s         20s         3          2.0x
send_report_email      5s         30s         3          2.0x
archive_report_files   2s         10s         2          2.0x
log_execution          1s          5s         2          2.0x
```

### Failure Scenarios

**Transient Failures** (Automatic Retry)
- Database connection timeout
- Network interruptions
- Temporary SMTP errors

**Permanent Failures** (Manual Intervention)
- Invalid report configuration
- Stored procedure errors
- Insufficient permissions

**Non-Critical Failures** (Continue Workflow)
- Email send failure (logged, workflow continues)
- Archive failure (logged, workflow continues)

## Scalability

### Horizontal Scaling

**Workers:**
- Deploy multiple worker processes
- Workers poll same task queue
- Automatic load distribution
- No shared state between workers

**API:**
- Multiple API instances behind load balancer
- Stateless design
- Shared Temporal client connection

### Performance Optimization

**Database:**
- Connection pooling (10 connections, 20 max overflow)
- Pre-ping for connection validation
- Query optimization

**File Generation:**
- Streaming for large datasets
- Concurrent file generation
- Compression options

**Temporal:**
- Workflow execution timeout: 3600s
- Activity timeouts: 30s-600s
- Task queue partitioning

## Security

### Data Protection
- Database: Encrypted connections (TLS)
- Email: SMTP TLS/SSL
- Files: Optional at-rest encryption
- Credentials: Environment variables only

### Access Control
- API: Add authentication middleware
- Database: Principle of least privilege
- Files: Directory permissions

### Audit Trail
- Complete workflow history in Temporal
- Execution logs in database
- Structured application logs

## Monitoring

### Metrics
- Workflow success/failure rates
- Activity execution times
- Queue depth and latency
- Worker health

### Logging
- Structured JSON logs
- Log levels: DEBUG, INFO, WARNING, ERROR
- Context: workflow_id, report_id, activity

### Alerting
- Failed workflows
- Prolonged queue delays
- Database connection failures
- Email delivery issues

## Deployment Topology

### Development
```
Single Machine:
- Temporal (docker-compose)
- Worker (1 instance)
- API (1 instance)
- SQL Server (remote/local)
```

### Production
```
Distributed:
- Temporal Cluster (3+ nodes)
- Workers (5+ instances across multiple VMs)
- API (3+ instances + Load Balancer)
- SQL Server (High Availability)
- Monitoring Stack (Prometheus + Grafana)
```

## Technology Stack

| Layer          | Technology        | Version |
|----------------|-------------------|---------|
| Orchestration  | Temporal          | 1.6+    |
| API            | FastAPI           | 0.109+  |
| Database ORM   | SQLAlchemy        | 2.0+    |
| Database       | SQL Server        | 2019+   |
| Data Processing| Pandas            | 2.1+    |
| File Generation| openpyxl          | 3.1+    |
| Email          | aiosmtplib        | 3.0+    |
| Logging        | structlog         | 24.1+   |
| Runtime        | Python            | 3.10+   |

## Future Enhancements

1. **Scheduled Workflows**: Temporal Schedule API integration
2. **Report Versioning**: Track report definition changes
3. **Data Validation**: Pre-execution data quality checks
4. **PDF Generation**: Enhanced PDF reports with charts
5. **FTP Delivery**: Automated file transfer to FTP servers
6. **Webhooks**: Notify external systems on completion
7. **Multi-tenancy**: Isolated workflows per customer
8. **Caching**: Query result caching for frequent reports
