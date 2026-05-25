# Invoice Processing & Daily Export System


Processes invoice PDFs asynchronously with **FastAPI**, **Celery**, **SQLAlchemy**, **Microsoft SQL Server**, and **invoice2data**. Generates daily exports via a **SQL Server Stored Procedure**.

---

## Project Structure

```
project/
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
│   └── templates/
│       └── sample_invoice.yml  # invoice2data template
├── invoices/
│   ├── pending/                # Drop PDFs here
│   ├── processed/
│   └── failed/
├── exports/                    # Daily CSV/JSON files
├── sql/
│   ├── 01_create_database.sql
│   ├── 02_create_schema.sql
│   └── 03_stored_procedure_daily_export.sql
├── scripts/
│   ├── generate_sample_invoice.py
│   └── init_sqlserver.sh
├── postman/
├── requirements.txt
├── docker-compose.yml
└── README.md
```

---

## Prerequisites

| Component | Version / Notes |
|-----------|-----------------|
| Python | 3.11+ |
| Microsoft SQL Server | 2019+ (Docker image provided) |
| ODBC Driver | [ODBC Driver 18 for SQL Server](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server) |
| Redis | 7+ (Celery broker) |
| poppler-utils | Required by invoice2data `pdftotext` (`sudo apt install poppler-utils`) |
| unixODBC | `sudo apt install unixodbc unixodbc-dev` (Linux pyodbc dependency) |

---

## 1. Project Setup

```bash

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install reportlab   # optional: generate sample PDFs
cp .env.example .env    # edit DATABASE_URL if needed
```

> **Quick test guide:** See [QUICKSTART.md](QUICKSTART.md)  
> **Note:** `.env` uses `pymssql` by default (works without unixODBC). For production ODBC, switch `DATABASE_URL` to `mssql+pyodbc://...` after installing ODBC Driver 18.

---

## 2. SQL Server Setup

### Option A — Docker (recommended)

```bash
docker compose up -d
# Wait ~30s for SQL Server to start, then:
chmod +x scripts/init_sqlserver.sh
./scripts/init_sqlserver.sh
```

Or run scripts manually:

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

### Option B — Existing SQL Server

Run the three scripts in `sql/` in order against your instance. Update `DATABASE_URL` in `.env`.

**Stored Procedure:** `dbo.usp_GetDailyProcessedInvoices` returns all `processed` invoices where `CAST(processed_at AS DATE)` equals the export date (default: today UTC).

---

## 3. Run FastAPI

```bash
source .venv/bin/activate
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

- API docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

---

## 4. Run Celery Worker

```bash
source .venv/bin/activate
celery -A app.celery_app worker --loglevel=info
```

---

## 5. Run Celery Beat Scheduler

```bash
source .venv/bin/activate
celery -A app.celery_app beat --loglevel=info
```

**Schedule:** Every **5 minutes** (configurable via `CELERY_BEAT_SCHEDULE_MINUTES` in `.env`).  
Beat enqueues `process_pending_invoices`; workers execute extraction and DB writes.

---

## 6. How to Test APIs

### Generate sample invoices

```bash
python scripts/generate_sample_invoice.py
# Creates PDFs in invoices/pending/
```

### API flow

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/process-invoices` | Queue Celery task to scan `invoices/pending/` |
| GET | `/api/tasks/{task_id}` | Poll task status (PENDING, STARTED, SUCCESS, FAILURE) |
| GET | `/api/invoices?status=processed` | List stored invoices |
| POST | `/api/export/daily?sync=true` | Run export immediately (demo) |
| POST | `/api/export/daily` | Queue async export via Celery |

**Example:**

```bash
# Trigger processing
curl -X POST http://localhost:8000/api/process-invoices

# Check task (replace TASK_ID)
curl http://localhost:8000/api/tasks/TASK_ID

# List invoices
curl "http://localhost:8000/api/invoices?status=processed"

# Daily export (sync for demo)
curl -X POST "http://localhost:8000/api/export/daily?sync=true" \
  -H "Content-Type: application/json" \
  -d '{"format": "csv"}'
```

Import `postman/Invoice_Processing_API.postman_collection.json` for interactive testing.

---

## 7. Architecture Explanation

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
        B[Beat: every 5 min]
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

### API flow

1. Client calls **POST /api/process-invoices** → FastAPI enqueues Celery task → returns `task_id`.
2. Worker scans `invoices/pending/`, runs **invoice2data** (with YAML templates), falls back to **pdfplumber** regex extraction.
3. Valid data → SQLAlchemy insert/update with status `processed` → file moved to `processed/`.
4. Invalid/duplicate → status `failed` + `error_message` → file moved to `failed/`.
5. **GET /api/tasks/{id}** reads result from Redis backend.
6. **POST /api/export/daily** calls stored procedure → writes `exports/processed_invoices_YYYY-MM-DD.csv`.

### Celery: workers vs Beat

| Role | Responsibility |
|------|----------------|
| **Beat** | Scheduler only — publishes tasks on cron schedule |
| **Worker** | Executes tasks — CPU/IO bound PDF parsing |
| **Broker (Redis)** | Message queue between API/Beat and workers |
| **Result backend** | Stores task return values for status API |

### Error handling

| Scenario | Behavior |
|----------|----------|
| Invalid PDF | Catch exception → `failed` status → move to `failed/` |
| Extraction failure | Same + log + optional retry (Celery autoretry) |
| DB connection failure | Task retries up to 3 times with backoff |
| Duplicate filename (already processed) | Skip re-processing, move file to `processed/` |
| Duplicate invoice_number | Mark `failed` with message |
| Celery task failure | `FAILURE` state visible via task status API |

---

## 8. Assumptions

1. **Invoice templates:** Real-world invoices need vendor-specific YAML templates for invoice2data; a sample template plus regex fallback is provided for demos.
2. **Date matching for export:** “Current day” uses UTC date of `processed_at` (aligned with `GETUTCDATE()` in the stored procedure).
3. **Currency:** Defaults to `USD` when amount is found but currency is missing.
4. **Single-tenant:** No authentication on APIs (assignment scope).
5. **File types:** Only `.pdf` in `pending/` are processed.
6. **SQL schema:** SQLAlchemy `create_all` on startup complements manual SQL scripts; production would use migrations (Alembic).

---

## 9. Submission Checklist

- [x] GitHub-ready project structure
- [x] SQL scripts (`sql/`)
- [x] Sample invoice generator (`scripts/generate_sample_invoice.py`)
- [x] README (this file)
- [x] `requirements.txt`
- [x] Docker Compose (SQL Server + Redis)
- [x] Postman collection

---

## 10. Live Demo Talking Points

1. Show folder structure and drop a PDF into `pending/`.
2. Start worker + Beat; show Beat log enqueueing tasks.
3. POST process-invoices → GET task status → GET invoices in Swagger.
4. Query SQL Server `SELECT * FROM invoices`.
5. `EXEC usp_GetDailyProcessedInvoices @ExportDate = '2026-05-21'`.
6. POST export/daily → open CSV in `exports/`.
7. Place corrupt PDF → show `failed/` folder and failed API record.

---

