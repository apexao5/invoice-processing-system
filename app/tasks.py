import logging

from celery.exceptions import MaxRetriesExceededError

from app.celery_app import celery_app
from app.database import get_session_factory
from app.services.export_service import run_daily_export
from app.services.invoice_processor import process_single_invoice, scan_pending_pdfs

logger = logging.getLogger(__name__)


@celery_app.task(
    bind=True,
    name="app.tasks.process_pending_invoices",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def process_pending_invoices(self):
    """Scan pending folder and process each PDF asynchronously."""
    pdfs = scan_pending_pdfs()
    logger.info("Celery task %s: found %d PDF(s) in pending folder", self.request.id, len(pdfs))

    if not pdfs:
        return {"processed": 0, "failed": 0, "files": []}

    db = get_session_factory()()
    processed, failed, details = 0, 0, []

    try:
        for pdf_path in pdfs:
            try:
                record = process_single_invoice(db, pdf_path)
                if record.status.value == "processed":
                    processed += 1
                else:
                    failed += 1
                entry = {
                    "filename": record.filename,
                    "status": record.status.value,
                    "invoice_number": record.invoice_number,
                }
                if record.status.value == "failed" and record.error_message:
                    entry["error_message"] = record.error_message
                details.append(entry)
            except Exception as exc:
                failed += 1
                logger.exception("Error processing %s: %s", pdf_path.name, exc)
                details.append({"filename": pdf_path.name, "status": "failed", "error": str(exc)})
        return {"processed": processed, "failed": failed, "files": details}
    except Exception as exc:
        logger.exception("Batch processing failed, retrying: %s", exc)
        raise self.retry(exc=exc)
    finally:
        db.close()


@celery_app.task(
    bind=True,
    name="app.tasks.generate_daily_export",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 3},
)
def generate_daily_export(self, export_format: str = "csv"):
    """Call stored procedure and write daily export file."""
    db = get_session_factory()()
    try:
        result = run_daily_export(db, fmt=export_format)
        return result
    except MaxRetriesExceededError:
        logger.error("Daily export exhausted retries")
        raise
    except Exception as exc:
        logger.exception("Daily export failed: %s", exc)
        raise self.retry(exc=exc)
    finally:
        db.close()
