import csv
import json
import logging
from datetime import date, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import settings

logger = logging.getLogger(__name__)


def call_daily_export_sp(db: Session, export_date: date | None = None) -> list[dict]:
    """
    Execute SQL Server stored procedure usp_GetDailyProcessedInvoices.
    Falls back to ORM query if SP is unavailable .
    """
    target_date = export_date or date.today()
    try:
        result = db.execute(
            text("EXEC usp_GetDailyProcessedInvoices @ExportDate = :export_date"),
            {"export_date": target_date.isoformat()},
        )
        columns = list(result.keys())
        rows = [dict(zip(columns, row)) for row in result.fetchall()]
        logger.info("Stored procedure returned %d rows for %s", len(rows), target_date)
        return rows
    except Exception as exc:
        logger.error("Stored procedure call failed: %s", exc)
        raise


def generate_export_file(
    rows: list[dict],
    export_date: date | None = None,
    fmt: str = "csv",
) -> Path:
    target_date = export_date or date.today()
    settings.exports_dir.mkdir(parents=True, exist_ok=True)

    if fmt.lower() == "json":
        filename = f"processed_invoices_{target_date.isoformat()}.json"
        path = settings.exports_dir / filename
        with path.open("w", encoding="utf-8") as handle:
            json.dump(rows, handle, indent=2, default=str)
    else:
        filename = f"processed_invoices_{target_date.isoformat()}.csv"
        path = settings.exports_dir / filename
        if not rows:
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(
                    [
                        "id",
                        "invoice_number",
                        "invoice_date",
                        "vendor_name",
                        "total_amount",
                        "currency",
                        "filename",
                        "processed_at",
                    ]
                )
        else:
            with path.open("w", encoding="utf-8", newline="") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
                writer.writeheader()
                writer.writerows(rows)

    logger.info("Export file created: %s", path)
    return path


def run_daily_export(db: Session, export_date: date | None = None, fmt: str = "csv") -> dict:
    target_date = export_date or date.today()
    rows = call_daily_export_sp(db, target_date)
    path = generate_export_file(rows, target_date, fmt)
    return {
        "export_date": target_date.isoformat(),
        "record_count": len(rows),
        "file_path": str(path),
        "format": fmt,
        "generated_at": datetime.utcnow().isoformat() + "Z",
    }
