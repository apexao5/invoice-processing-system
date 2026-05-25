from typing import Any

from celery.result import AsyncResult
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.schemas import (
    ExportResponse,
    ExportTriggerRequest,
    InvoiceListResponse,
    InvoiceResponse,
    TaskStatusResponse,
    TaskTriggerResponse,
)
from app.celery_app import celery_app
from app.database import get_db
from app.models import Invoice, InvoiceStatus
from app.services.export_service import run_daily_export
from app.tasks import generate_daily_export, process_pending_invoices

router = APIRouter(prefix="/api", tags=["invoices"])


@router.post("/process-invoices", response_model=TaskTriggerResponse)
def trigger_invoice_processing():
    """Trigger asynchronous invoice processing for all PDFs in pending/."""
    task = process_pending_invoices.delay()
    return TaskTriggerResponse(
        task_id=task.id,
        message="Invoice processing task queued. Check status with GET /api/tasks/{task_id}",
    )


@router.get("/tasks/{task_id}", response_model=TaskStatusResponse)
def get_task_status(task_id: str):
    """Return Celery task state and result."""
    result: AsyncResult = AsyncResult(task_id, app=celery_app)
    payload: dict[str, Any] = {
        "task_id": task_id,
        "status": result.status,
        "result": result.result if result.successful() else None,
        "error": str(result.result) if result.failed() else None,
    }
    return TaskStatusResponse(**payload)


@router.get("/invoices", response_model=InvoiceListResponse)
def get_processed_invoices(
    status: str | None = Query(default="processed", description="Filter by status"),
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """List invoice records; defaults to successfully processed invoices."""
    query = db.query(Invoice)
    if status:
        try:
            status_enum = InvoiceStatus(status.lower())
            query = query.filter(Invoice.status == status_enum)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=f"Invalid status: {status}") from exc

    total = query.count()
    rows = query.order_by(Invoice.id.desc()).offset(skip).limit(limit).all()
    return InvoiceListResponse(
        total=total,
        invoices=[InvoiceResponse.model_validate(row) for row in rows],
    )


@router.post("/export/daily", response_model=ExportResponse)
def trigger_daily_export(
    body: ExportTriggerRequest | None = None,
    sync: bool = Query(default=False, description="Run export synchronously (demo/testing)"),
):
    """
    Trigger daily export via Celery (default) or run synchronously when sync=true.
    Uses stored procedure usp_GetDailyProcessedInvoices.
    """
    export_format = (body.format if body else "csv").lower()

    if sync:
        from app.database import get_session_factory

        db = get_session_factory()()
        try:
            result = run_daily_export(db, fmt=export_format)
            return ExportResponse(
                message="Daily export completed synchronously",
                export_date=result["export_date"],
                record_count=result["record_count"],
                file_path=result["file_path"],
                format=result["format"],
            )
        except Exception as exc:
            raise HTTPException(status_code=500, detail=str(exc)) from exc
        finally:
            db.close()

    task = generate_daily_export.delay(export_format=export_format)
    return ExportResponse(
        task_id=task.id,
        message="Daily export task queued. Poll GET /api/tasks/{task_id} for result.",
        format=export_format,
    )
