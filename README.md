# data-pipeline-temporal-snowflake
Enterprise-grade data pipeline orchestration using Temporal workflows, Python ETL, Snowflake, and DBT for resilient data processing

## Overview

This repository demonstrates a production-grade data pipeline architecture leveraging:
- **Temporal** for durable workflow orchestration and error handling
- **Python** for ETL logic and data transformations
- **Snowflake** as the cloud data warehouse
- **dbt** for data modeling and transformation

## Architecture

### Components

```
┌─────────────┐     ┌──────────────┐     ┌──────────────┐
│   Source    │────▶│   Temporal   │────▶│  Snowflake   │
│   Systems   │     │   Workflows  │     │  Data Warehouse │
└─────────────┘     └──────────────┘     └──────────────┘
                           │                      │
                           ▼                      ▼
                    ┌──────────────┐     ┌──────────────┐
                    │   Python     │     │     dbt      │
                    │   Workers    │     │ Transformations │
                    └──────────────┘     └──────────────┘
```

### Key Features

- **Resilient Orchestration**: Temporal workflows handle retries, timeouts, and failure recovery automatically
- **Scalable Processing**: Horizontal scaling of Python workers for parallel data ingestion
- **Version Control**: All transformations tracked in Git with dbt
- **Data Quality**: Built-in testing and validation at each stage
- **Observability**: Comprehensive logging and monitoring through Temporal UI

## Project Structure

```
.
├── workflows/          # Temporal workflow definitions
├── activities/         # Temporal activity implementations
├── etl/               # Python ETL scripts
├── dbt/               # dbt project for transformations
├── config/            # Configuration files
├── tests/             # Unit and integration tests
└── docker/            # Docker configuration
```

## Prerequisites

- Python 3.9+
- Docker and Docker Compose
- Snowflake account with appropriate credentials
- Temporal server (local or cloud)

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/Sham-pro-dataeng/data-pipeline-temporal-snowflake.git
cd data-pipeline-temporal-snowflake
```

### 2. Set Up Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure Credentials

Create a `.env` file:

```bash
# Snowflake
SNOWFLAKE_ACCOUNT=your_account
SNOWFLAKE_USER=your_user
SNOWFLAKE_PASSWORD=your_password
SNOWFLAKE_DATABASE=your_database
SNOWFLAKE_WAREHOUSE=your_warehouse
SNOWFLAKE_SCHEMA=your_schema

# Temporal
TEMPORAL_HOST=localhost:7233
TEMPORAL_NAMESPACE=default
```

### 4. Start Temporal Server (Local Development)

```bash
docker-compose up -d
```

### 5. Run Temporal Workers

```bash
python -m workers.main
```

### 6. Execute Workflows

```bash
python -m cli.trigger_workflow --workflow data_ingestion
```

## Workflow Examples

### Data Ingestion Workflow

Orchestrates end-to-end data ingestion from source systems to Snowflake:

1. Extract data from source APIs/databases
2. Validate and transform data
3. Load to Snowflake staging tables
4. Trigger dbt transformations
5. Run data quality checks

### Incremental Load Workflow

Handles incremental updates with change data capture:

1. Query source system for changes since last run
2. Apply transformations
3. Merge into target tables
4. Update metadata and lineage

## dbt Integration

### Running dbt Models

```bash
cd dbt
dbt run --profiles-dir ./profiles
dbt test
```

### Model Structure

- `staging/`: Raw data models from source systems
- `intermediate/`: Business logic transformations
- `marts/`: Final analytics-ready tables

## Testing

### Run Unit Tests

```bash
pytest tests/unit
```

### Run Integration Tests

```bash
pytest tests/integration
```

## Monitoring

- **Temporal UI**: http://localhost:8080 (local)
- **Workflow History**: View execution history and debug failures
- **Metrics**: Custom metrics exported to monitoring systems

## Deployment

### Docker

```bash
docker build -t data-pipeline:latest .
docker run -e SNOWFLAKE_USER=xxx data-pipeline:latest
```

### Kubernetes

Deploy using Helm charts (coming soon)

## Best Practices

1. **Idempotency**: All activities are idempotent for safe retries
2. **Error Handling**: Structured error handling with custom retry policies
3. **Logging**: Comprehensive logging at workflow and activity levels
4. **Configuration**: Environment-specific configs separate from code
5. **Testing**: Unit tests for activities, integration tests for workflows

## Contributing

Contributions are welcome! Please:

1. Fork the repository
2. Create a feature branch
3. Make your changes with tests
4. Submit a pull request

## License

MIT License - see LICENSE file for details

## Resources

- [Temporal Documentation](https://docs.temporal.io/)
- [Snowflake Documentation](https://docs.snowflake.com/)
- [dbt Documentation](https://docs.getdbt.com/)

## Contact

For questions or issues, please open a GitHub issue or contact the maintainers.
