from celery import Celery
from celery.schedules import crontab

from app.config import settings

celery_app = Celery(
    "invoice_processor",
    broker=settings.celery_broker_url,
    backend=settings.celery_result_backend,
    include=["app.tasks"],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_default_retry_delay=60,
    task_max_retries=3,
)

# Celery Beat: scan pending folder every N minutes (configurable)
minutes = settings.celery_beat_schedule_minutes
celery_app.conf.beat_schedule = {
    "scan-and-process-invoices": {
        "task": "app.tasks.process_pending_invoices",
        "schedule": crontab(minute=f"*/{minutes}"),
    },
}
