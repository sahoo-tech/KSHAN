"""Supplier invoice OCR and structured line-item parser (PDF, image, JSON/CSV)."""
from __future__ import annotations

import io
import json
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List, Optional

import pdfplumber

from app.modules.products.units import normalize_unit


@dataclass
class ExtractedInvoiceData:
    supplier_name: Optional[str]
    invoice_number: Optional[str]
    invoice_date: Optional[str]
    total_amount: Optional[Decimal]
    tax_amount: Optional[Decimal]
    discount_amount: Optional[Decimal]
    lines: List[Dict[str, Any]]
    ocr_engine: str
    confidence: float


def _parse_invoice_text(text: str, engine: str, base_confidence: float) -> ExtractedInvoiceData:
    inv_num_match = re.search(r"(?:invoice|inv|bill)\s*(?:no\.?|#|number)?\s*[:\-]?\s*([A-Z0-9\-/]{3,})", text, re.I)
    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}[/\-]\d{2}[/\-]\d{4})", text)
    sup_match = re.search(r"(?:supplier|vendor|from)\s*[:\-]\s*(.+)", text, re.I)
    total_match = re.search(r"(?:grand\s*total|total\s*amount|total)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d{1,2})?)", text, re.I)
    tax_match = re.search(r"(?:gst|tax)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d{1,2})?)", text, re.I)
    disc_match = re.search(r"(?:discount)\s*[:\-]?\s*(?:rs\.?|inr|₹)?\s*(\d+(?:\.\d{1,2})?)", text, re.I)

    lines: List[Dict[str, Any]] = []
    # Match structured product lines: e.g. "Basmati Rice | 10 kg | 95.00 | 950.00" or "Basmati Rice 10 kg @ 95"
    line_pattern = re.compile(
        r"^(?P<desc>[A-Za-z0-9\s\-&()]{3,60}?)\s*[|\t,]?\s+(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>kg|g|l|ml|pc|pcs|piece|packet|pkt|box|dozen)?\s*(?:@|x|\|)?\s*(?:rs\.?|inr|₹)?\s*(?P<cost>\d+(?:\.\d{1,2})?)",
        re.I,
    )
    for raw_line in text.splitlines():
        stripped = raw_line.strip()
        if not stripped or any(k in stripped.lower() for k in ("invoice", "total", "supplier", "tax", "gst", "discount")):
            continue
        m = line_pattern.match(stripped)
        if m:
            lines.append(
                {
                    "description": m.group("desc").strip(),
                    "quantity": float(m.group("qty")),
                    "unit": normalize_unit(m.group("unit") or "piece"),
                    "unit_cost": float(m.group("cost")),
                }
            )

    conf = base_confidence if (inv_num_match and lines) else max(0.35, base_confidence - 0.25)
    return ExtractedInvoiceData(
        supplier_name=sup_match.group(1).strip() if sup_match else None,
        invoice_number=inv_num_match.group(1).strip() if inv_num_match else None,
        invoice_date=date_match.group(1).strip() if date_match else None,
        total_amount=Decimal(total_match.group(1)) if total_match else None,
        tax_amount=Decimal(tax_match.group(1)) if tax_match else None,
        discount_amount=Decimal(disc_match.group(1)) if disc_match else None,
        lines=lines,
        ocr_engine=engine,
        confidence=round(conf, 3),
    )


def extract_supplier_invoice(data: bytes, filename: str) -> ExtractedInvoiceData:
    lower = (filename or "").lower()
    if lower.endswith(".json"):
        parsed = json.loads(data.decode("utf-8"))
        raw_lines = parsed.get("lines", [])
        norm_lines = [
            {
                "description": str(ln.get("description", "")),
                "quantity": float(ln.get("quantity", 0)),
                "unit": normalize_unit(str(ln.get("unit", "piece"))),
                "unit_cost": float(ln.get("unit_cost", 0)),
            }
            for ln in raw_lines
        ]
        return ExtractedInvoiceData(
            supplier_name=parsed.get("supplier_name"),
            invoice_number=parsed.get("invoice_number"),
            invoice_date=parsed.get("invoice_date"),
            total_amount=Decimal(str(parsed["total_amount"])) if parsed.get("total_amount") is not None else None,
            tax_amount=Decimal(str(parsed["tax_amount"])) if parsed.get("tax_amount") is not None else None,
            discount_amount=Decimal(str(parsed["discount_amount"])) if parsed.get("discount_amount") is not None else None,
            lines=norm_lines,
            ocr_engine="electronic_json",
            confidence=0.98,
        )

    if lower.endswith(".pdf"):
        text_parts: List[str] = []
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            for page in pdf.pages:
                txt = page.extract_text() or ""
                text_parts.append(txt)
        return _parse_invoice_text("\n".join(text_parts), engine="pdfplumber", base_confidence=0.88)

    if lower.endswith((".txt", ".csv")):
        return _parse_invoice_text(data.decode("utf-8", errors="replace"), engine="text_parser", base_confidence=0.90)

    # Image OCR via pytesseract if binary is installed; graceful fallback otherwise
    try:
        import pytesseract
        from PIL import Image

        img = Image.open(io.BytesIO(data))
        text = pytesseract.image_to_string(img)
        return _parse_invoice_text(text, engine="pytesseract", base_confidence=0.78)
    except Exception:
        return ExtractedInvoiceData(
            supplier_name=None,
            invoice_number=None,
            invoice_date=None,
            total_amount=None,
            tax_amount=None,
            discount_amount=None,
            lines=[],
            ocr_engine="ocr_unavailable_manual_review",
            confidence=0.20,
        )
