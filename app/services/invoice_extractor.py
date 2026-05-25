import logging
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

import pdfplumber
from invoice2data import extract_data
from invoice2data.extract.loader import read_templates
from invoice2data.input import pdftotext

logger = logging.getLogger(__name__)

TEMPLATE_DIR = Path(__file__).resolve().parent.parent / "templates"


@lru_cache
def _get_invoice_templates():
    """Load YAML templates as InvoiceTemplate instances (required by invoice2data)."""
    templates = read_templates(folder=str(TEMPLATE_DIR))
    logger.info("Loaded %d invoice2data template(s) from %s", len(templates), TEMPLATE_DIR)
    return templates


def _normalize_amount(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = re.sub(r"[^\d.,-]", "", str(value))
    if not cleaned:
        return None
    # European vs US: if both separators, last one is decimal
    if "," in cleaned and "." in cleaned:
        if cleaned.rfind(",") > cleaned.rfind("."):
            cleaned = cleaned.replace(".", "").replace(",", ".")
        else:
            cleaned = cleaned.replace(",", "")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def _fallback_extract(pdf_path: Path) -> dict[str, Any]:
    """Regex-based fallback when invoice2data has no matching template."""
    text = ""
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text += (page.extract_text() or "") + "\n"

    data: dict[str, Any] = {"issuer": None, "date": None, "invoice_number": None, "amount": None, "currency": None}

    number_match = re.search(
        r"Invoice\s+Number:\s*([A-Z0-9][-A-Z0-9/]+)",
        text,
        re.IGNORECASE,
    )
    if not number_match:
        number_match = re.search(
            r"(?:invoice\s*#?\s*)([A-Z]{2,}-\d[\w-]*)",
            text,
            re.IGNORECASE,
        )
    if number_match:
        data["invoice_number"] = number_match.group(1).strip()

    date_match = re.search(
        r"(?:invoice\s*date|date)[:\s]*(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4})",
        text,
        re.IGNORECASE,
    )
    if date_match:
        data["date"] = date_match.group(1).strip()

    vendor_match = re.search(
        r"(?:From|Vendor|Supplier):\s*([^\n]+)",
        text,
        re.IGNORECASE,
    )
    if vendor_match:
        data["issuer"] = vendor_match.group(1).strip()

    amount_match = re.search(
        r"(?:total|amount\s*due|grand\s*total)[:\s]*(?:USD|EUR|GBP|\$|€|£)?\s*([\d,]+\.?\d*)",
        text,
        re.IGNORECASE,
    )
    if amount_match:
        data["amount"] = amount_match.group(1)
        currency_match = re.search(r"(USD|EUR|GBP)", text[: amount_match.start() + 50], re.IGNORECASE)
        if currency_match:
            data["currency"] = currency_match.group(1).upper()
        elif "$" in text[amount_match.start() - 5 : amount_match.start() + 5]:
            data["currency"] = "USD"

    return data


def extract_invoice_fields(pdf_path: Path) -> dict[str, Any]:
    """
    Extract invoice fields using invoice2data, with pdfplumber fallback.
    Returns normalized dict with keys: invoice_number, invoice_date, vendor_name, total_amount, currency.
    """
    raw: dict[str, Any] | list[dict[str, Any]] | None = None

    try:
        raw = extract_data(
            str(pdf_path),
            input_module=pdftotext,
            templates=_get_invoice_templates(),
        )
    except Exception as exc:
        logger.warning("invoice2data extraction failed for %s: %s", pdf_path.name, exc)

    if isinstance(raw, list) and raw:
        raw = raw[0]

    if not raw or not isinstance(raw, dict):
        logger.info("Using fallback extractor for %s", pdf_path.name)
        raw = _fallback_extract(pdf_path)

    invoice_number = raw.get("invoice_number") or raw.get("invoice_no")
    invoice_date = raw.get("date") or raw.get("invoice_date")
    vendor_name = raw.get("issuer") or raw.get("partner_name") or raw.get("vendor")
    total_amount = _normalize_amount(raw.get("amount") or raw.get("total"))
    currency = raw.get("currency")

    if not currency and total_amount is not None:
        currency = "USD"

    return {
        "invoice_number": str(invoice_number).strip() if invoice_number else None,
        "invoice_date": str(invoice_date).strip() if invoice_date else None,
        "vendor_name": str(vendor_name).strip() if vendor_name else None,
        "total_amount": total_amount,
        "currency": str(currency).strip().upper() if currency else None,
    }
