from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TaskTriggerResponse(BaseModel):
    task_id: str
    message: str


class TaskStatusResponse(BaseModel):
    task_id: str
    status: str
    result: Any | None = None
    error: str | None = None


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str | None
    invoice_date: str | None
    vendor_name: str | None
    total_amount: float | None
    currency: str | None
    filename: str
    status: str
    error_message: str | None
    processed_at: datetime | None
    created_at: datetime | None

    model_config = {"from_attributes": True}


class InvoiceListResponse(BaseModel):
    total: int
    invoices: list[InvoiceResponse]


class ExportTriggerRequest(BaseModel):
    format: str = Field(default="csv", pattern="^(csv|json)$")


class ExportResponse(BaseModel):
    task_id: str | None = None
    export_date: str | None = None
    record_count: int | None = None
    file_path: str | None = None
    format: str | None = None
    message: str
