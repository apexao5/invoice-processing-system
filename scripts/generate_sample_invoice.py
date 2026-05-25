#!/usr/bin/env python3
"""Generate a minimal sample invoice PDF for testing (requires reportlab)."""

import sys
from pathlib import Path

try:
    from reportlab.lib.pagesizes import letter
    from reportlab.pdfgen import canvas
except ImportError:
    print("Install reportlab: pip install reportlab")
    sys.exit(1)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_DIR = PROJECT_ROOT / "invoices" / "pending"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def create_invoice(path: Path, invoice_number: str, vendor: str, amount: str, inv_date: str):
    c = canvas.Canvas(str(path), pagesize=letter)
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, 720, vendor)
    c.setFont("Helvetica", 12)
    c.drawString(72, 690, "INVOICE")
    c.drawString(72, 660, f"Invoice Number: {invoice_number}")
    c.drawString(72, 640, f"Invoice Date: {inv_date}")
    c.drawString(72, 600, f"From: {vendor}")
    c.drawString(72, 560, "Line items omitted for sample.")
    c.drawString(72, 520, f"Total: USD {amount}")
    c.drawString(72, 500, f"Amount Due: USD {amount}")
    c.save()


if __name__ == "__main__":
    create_invoice(
        OUTPUT_DIR / "sample_invoice_001.pdf",
        "INV-2026-001",
        "Sample Vendor Inc",
        "1,250.00",
        "05/21/2026",
    )
    create_invoice(
        OUTPUT_DIR / "sample_invoice_002.pdf",
        "INV-2026-002",
        "Acme Supplies LLC",
        "890.50",
        "05/21/2026",
    )
    print(f"Created sample PDFs in {OUTPUT_DIR}")
