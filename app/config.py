from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Invoice Processing System"
    log_level: str = "INFO"

    invoices_pending_dir: Path = PROJECT_ROOT / "invoices" / "pending"
    invoices_processed_dir: Path = PROJECT_ROOT / "invoices" / "processed"
    invoices_failed_dir: Path = PROJECT_ROOT / "invoices" / "failed"
    exports_dir: Path = PROJECT_ROOT / "exports"

    database_url: str = (
        "mssql+pyodbc://sa:YourStrong!Passw0rd@localhost:1433/InvoiceDB"
        "?driver=ODBC+Driver+18+for+SQL+Server&TrustServerCertificate=yes"
    )

    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"
    celery_beat_schedule_minutes: int = 5


settings = Settings()

# Ensure runtime folders exist
for folder in (
    settings.invoices_pending_dir,
    settings.invoices_processed_dir,
    settings.invoices_failed_dir,
    settings.exports_dir,
):
    folder.mkdir(parents=True, exist_ok=True)
