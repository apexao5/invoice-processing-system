import logging
import shutil
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.config import settings
from app.models import Invoice, InvoiceStatus
from app.services.invoice_extractor import extract_invoice_fields

logger = logging.getLogger(__name__)


def _unique_destination(directory: Path, filename: str) -> Path:
    target = directory / filename
    if not target.exists():
        return target
    stem = Path(filename).stem
    suffix = Path(filename).suffix
    counter = 1
    while True:
        candidate = directory / f"{stem}_{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def _move_file(source: Path, directory: Path) -> Path:
    destination = _unique_destination(directory, source.name)
    shutil.move(str(source), str(destination))
    return destination


def scan_pending_pdfs() -> list[Path]:
    pending = settings.invoices_pending_dir
    return sorted(pending.glob("*.pdf")) + sorted(pending.glob("*.PDF"))


def process_single_invoice(db: Session, pdf_path: Path) -> Invoice:
    """
    Process one PDF: extract data, persist to DB, move file to processed/ or failed/.
    Handles duplicates by invoice_number + filename.
    """
    filename = pdf_path.name
    logger.info("Processing invoice file: %s", filename)

    existing = (
        db.query(Invoice)
        .filter(Invoice.filename == filename, Invoice.status == InvoiceStatus.PROCESSED)
        .first()
    )
    if existing:
        logger.warning("Duplicate skipped (already processed): %s", filename)
        _move_file(pdf_path, settings.invoices_processed_dir)
        return existing

    record = Invoice(filename=filename, status=InvoiceStatus.PENDING)
    db.add(record)
    db.flush()

    try:
        fields = extract_invoice_fields(pdf_path)

        if not fields.get("invoice_number"):
            raise ValueError("Could not extract invoice number from PDF")

        duplicate_number = (
            db.query(Invoice)
            .filter(
                Invoice.invoice_number == fields["invoice_number"],
                Invoice.status == InvoiceStatus.PROCESSED,
                Invoice.id != record.id,
            )
            .first()
        )
        if duplicate_number:
            raise ValueError(
                f"Duplicate invoice number already processed: {fields['invoice_number']}"
            )

        record.invoice_number = fields["invoice_number"]
        record.invoice_date = fields["invoice_date"]
        record.vendor_name = fields["vendor_name"]
        record.total_amount = fields["total_amount"]
        record.currency = fields["currency"]
        record.status = InvoiceStatus.PROCESSED
        record.processed_at = datetime.now(timezone.utc)
        record.error_message = None

        db.commit()
        db.refresh(record)

        _move_file(pdf_path, settings.invoices_processed_dir)
        logger.info("Successfully processed: %s", filename)
        return record

    except Exception as exc:
        db.rollback()
        record = db.query(Invoice).filter(Invoice.filename == filename).order_by(Invoice.id.desc()).first()
        if record is None:
            record = Invoice(filename=filename, status=InvoiceStatus.FAILED)
            db.add(record)

        record.status = InvoiceStatus.FAILED
        record.error_message = str(exc)
        record.processed_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(record)

        if pdf_path.exists():
            _move_file(pdf_path, settings.invoices_failed_dir)

        logger.error("Failed to process %s: %s", filename, exc)
        return record
