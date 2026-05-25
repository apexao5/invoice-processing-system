# Invoice Processing & Daily Export System

Backend service that processes invoice PDFs asynchronously and generates daily export files. Built with **FastAPI**, **Celery**, **Redis**, **SQLAlchemy**, **Microsoft SQL Server**, and **invoice2data** (with **pdfplumber** fallback). Daily exports are produced via the SQL Server stored procedure `dbo.usp_GetDailyProcessedInvoices`.

## Features

- Drop PDFs into `invoices/pending/` for background processing
- Extract invoice fields using YAML templates and regex fallback
- Persist results in SQL Server with `pending`, `processed`, and `failed` statuses
- REST API to trigger processing, poll tasks, list invoices, and run exports
- Scheduled scanning via Celery Beat (default: every 5 minutes)
- Daily CSV/JSON export driven by a stored procedure

## Project structure

```
├── app/
│   ├── main.py                 # FastAPI application
│   ├── config.py               # Settings & paths
│   ├── database.py             # SQLAlchemy engine & sessions
│   ├── models.py               # Invoice ORM model
│   ├── celery_app.py           # Celery + Beat schedule
│   ├── tasks.py                # Background tasks
│   ├── api/
│   │   ├── routes.py           # REST endpoints
│   │   └── schemas.py          # Pydantic models
│   ├── services/
│   │   ├── invoice_extractor.py
│   │   ├── invoice_processor.py
│   │   └── export_service.py
│   └── templates/              # invoice2data YAML templates
├── invoices/
│   ├── pending/                # Drop PDFs here
│   ├── processed/
│   └── failed/
├── exports/                    # Daily CSV/JSON output
├── samples/                    # Sample PDFs for testing
├── sql/
│   ├── 01_create_database.sql
│   ├── 02_create_schema.sql
│   └── 03_stored_procedure_daily_export.sql
├── scripts/
│   ├── generate_sample_invoice.py
│   ├── init_sqlserver.sh
│   └── run_tests.sh
├── postman/
├── requirements.txt
├── docker-compose.yml
└── README.md
```

## Prerequisites

| Component | Notes |
|-----------|--------|
| Python | 3.11+ |
| Microsoft SQL Server | 2019+ (Docker Compose provided) |
| Redis | 7+ (Celery broker and result backend) |
| poppler-utils | Required by invoice2data (`sudo apt install poppler-utils`) |
| ODBC Driver 18 | Optional; only if using `mssql+pyodbc://` instead of `pymssql` |

## Quick start

### 1. Clone and install

```bash
git clone https://github.com/apexao5/invoice-processing-system.git
cd invoice-processing-system

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install reportlab   # optional: generate sample PDFs
```

### 2. Configure environment

Create a `.env` file in the project root (see [Configuration](#configuration)). At minimum, set `DATABASE_URL`, Redis URLs, and paths if you change defaults.

### 3. Start infrastructure

```bash
docker compose up -d
# Wait ~30s for SQL Server, then initialize the database:
chmod +x scripts/init_sqlserver.sh
./scripts/init_sqlserver.sh
```

Redis is included in `docker-compose.yml`. Ensure `CELERY_BROKER_URL` and `CELERY_RESULT_BACKEND` in `.env` point to that instance (default: `localhost:6379`).

### 4. Run the application (three terminals)

**Terminal 1 — API**

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- Swagger UI: http://localhost:8000/docs  
- Health check: http://localhost:8000/health  

**Terminal 2 — Celery worker**

```bash
source .venv/bin/activate
celery -A app.celery_app worker --loglevel=info
```

**Terminal 3 — Celery Beat (optional)**

```bash
source .venv/bin/activate
celery -A app.celery_app beat --loglevel=info
```

Beat periodically enqueues `process_pending_invoices` so PDFs in `invoices/pending/` are scanned without calling the API.

### 5. Process sample invoices

```bash
# Use bundled samples or generate new ones
cp samples/*.pdf invoices/pending/
# or
python scripts/generate_sample_invoice.py
```

Then trigger processing via API or wait for Beat.

## Configuration

Environment variables are loaded from `.env` in the project root.

| Variable | Description | Example |
|----------|-------------|---------|
| `APP_NAME` | Application display name | `Invoice Processing System` |
| `LOG_LEVEL` | Logging level | `INFO` |
| `INVOICES_PENDING_DIR` | Folder for new PDFs | `invoices/pending` |
| `INVOICES_PROCESSED_DIR` | Successfully processed PDFs | `invoices/processed` |
| `INVOICES_FAILED_DIR` | Failed PDFs | `invoices/failed` |
| `EXPORTS_DIR` | Export output directory | `exports` |
| `DATABASE_URL` | SQLAlchemy connection string | `mssql+pymssql://sa:YourStrong%21Passw0rd@localhost:1433/InvoiceDB` |
| `CELERY_BROKER_URL` | Redis broker for Celery | `redis://localhost:6379/0` |
| `CELERY_RESULT_BACKEND` | Redis backend for task results | `redis://localhost:6379/1` |
| `CELERY_BEAT_SCHEDULE_MINUTES` | How often Beat scans `pending/` | `5` |

Example `.env`:

```env
APP_NAME=Invoice Processing System
LOG_LEVEL=INFO

INVOICES_PENDING_DIR=invoices/pending
INVOICES_PROCESSED_DIR=invoices/processed
INVOICES_FAILED_DIR=invoices/failed
EXPORTS_DIR=exports

DATABASE_URL=mssql+pymssql://sa:YourStrong%21Passw0rd@localhost:1433/InvoiceDB

CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/1
CELERY_BEAT_SCHEDULE_MINUTES=5
```

> **Note:** `.env` is not committed to git. Use `pymssql` (above) to avoid installing unixODBC locally. For ODBC, set `DATABASE_URL` to `mssql+pyodbc://...` with [ODBC Driver 18](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server).

## Database setup

### Docker (recommended)

`docker compose up -d` starts SQL Server and Redis. Run `./scripts/init_sqlserver.sh` to apply scripts in `sql/`.

Manual execution:

```bash
docker exec -it invoice_sqlserver /opt/mssql-tools18/bin/sqlcmd \
  -S localhost -U sa -P 'YourStrong!Passw0rd' -C \
  -i /docker-entrypoint-initdb.d/01_create_database.sql

docker exec -it invoice_sqlserver /opt/mssql-tools18/bin/sqlcmd \
  -S localhost -U sa -P 'YourStrong!Passw0rd' -C \
  -i /docker-entrypoint-initdb.d/02_create_schema.sql

docker exec -it invoice_sqlserver /opt/mssql-tools18/bin/sqlcmd \
  -S localhost -U sa -P 'YourStrong!Passw0rd' -C \
  -i /docker-entrypoint-initdb.d/03_stored_procedure_daily_export.sql
```

### Existing SQL Server

Run `sql/01_create_database.sql`, `02_create_schema.sql`, and `03_stored_procedure_daily_export.sql` in order. Update `DATABASE_URL` in `.env`.

**Stored procedure:** `dbo.usp_GetDailyProcessedInvoices` returns processed invoices where `CAST(processed_at AS DATE)` matches the export date (default: today UTC).

## API reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health check |
| POST | `/api/process-invoices` | Queue Celery task to scan `invoices/pending/` |
| GET | `/api/tasks/{task_id}` | Poll task status |
| GET | `/api/invoices` | List invoices (`?status=processed`, etc.) |
| POST | `/api/export/daily` | Queue daily export via Celery |
| POST | `/api/export/daily?sync=true` | Run export immediately |

### Example requests

```bash
curl -X POST http://localhost:8000/api/process-invoices

curl http://localhost:8000/api/tasks/TASK_ID

curl "http://localhost:8000/api/invoices?status=processed"

curl -X POST "http://localhost:8000/api/export/daily?sync=true" \
  -H "Content-Type: application/json" \
  -d '{"format": "csv"}'
```

Import `postman/Invoice_Processing_API.postman_collection.json` for interactive testing in Postman.

## Architecture

```mermaid
flowchart TB
    subgraph Input
        PDF[invoices/pending/*.pdf]
    end

    subgraph API[FastAPI]
        P1[POST /api/process-invoices]
        P2[GET /api/tasks/id]
        P3[GET /api/invoices]
        P4[POST /api/export/daily]
    end

    subgraph Queue[Redis]
        R[(Broker + Result Backend)]
    end

    subgraph Workers[Celery]
        W[Worker: process_pending_invoices]
        E[Worker: generate_daily_export]
        B[Beat schedule]
    end

    subgraph Processing
        I2D[invoice2data + template]
        FB[pdfplumber fallback]
        MV[Move to processed/ or failed/]
    end

    subgraph Data[SQL Server]
        ORM[(invoices table)]
        SP[usp_GetDailyProcessedInvoices]
    end

    subgraph Output
        EXP[exports/processed_invoices_DATE.csv]
    end

    PDF --> B
    PDF --> P1
    P1 --> R
    B --> R
    R --> W
    W --> I2D
    I2D --> FB
    W --> ORM
    W --> MV
    P4 --> R
    R --> E
    E --> SP
    SP --> EXP
    P3 --> ORM
```

### Processing flow

1. Client calls **POST /api/process-invoices** (or Beat runs on schedule) → task is queued → `task_id` returned.
2. Worker scans `invoices/pending/`, extracts data with **invoice2data** and YAML templates, then **pdfplumber** fallback.
3. Success → record saved as `processed` → file moved to `processed/`.
4. Failure or duplicate invoice number → `failed` + `error_message` → file moved to `failed/`.
5. **GET /api/tasks/{id}** reads task state from the Redis result backend.
6. **POST /api/export/daily** runs the stored procedure and writes `exports/processed_invoices_YYYY-MM-DD.csv` (or JSON).

### Celery components

| Component | Role |
|-----------|------|
| **Beat** | Scheduler; enqueues `process_pending_invoices` every N minutes |
| **Worker** | Executes tasks (PDF parsing, DB writes, exports) |
| **Broker** | Redis message queue (`CELERY_BROKER_URL`) |
| **Result backend** | Stores task results for the status API (`CELERY_RESULT_BACKEND`) |

### Error handling

| Scenario | Behavior |
|----------|----------|
| Invalid PDF | `failed` status; file moved to `failed/` |
| Extraction failure | Same; logged; Celery may retry |
| DB connection failure | Task retries with backoff |
| Duplicate filename (already processed) | Skipped; file moved to `processed/` |
| Duplicate invoice number | `failed` with error message |
| Celery task failure | Visible as `FAILURE` via task status API |


