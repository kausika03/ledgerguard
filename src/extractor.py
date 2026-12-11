"""
src/extractor.py — Dual Multimodal Invoice Extractor for LedgerGuard.

Primary Path:
  If GEMINI_API_KEY is available, invokes `gemini-2.5-flash` with structured Pydantic
  schema extraction via the `google-genai` SDK.

Deterministic Fallback Path:
  If GEMINI_API_KEY is missing or fails, extracts text using `pypdf` and parses all
  fields via deterministic regex heuristics, guaranteeing 100% offline functionality.
"""

import os
import re
import time
from io import BytesIO
from pathlib import Path
from typing import Optional, Tuple, Union
import pypdf
from dotenv import load_dotenv

from src.schemas import ExtractedInvoice, LineItem

load_dotenv()


def extract_text_from_pdf(pdf_source: Union[str, Path, bytes, BytesIO]) -> str:
    """Extracts raw text from PDF source using pypdf."""
    if isinstance(pdf_source, (str, Path)):
        reader = pypdf.PdfReader(str(pdf_source))
    elif isinstance(pdf_source, bytes):
        reader = pypdf.PdfReader(BytesIO(pdf_source))
    else:
        reader = pypdf.PdfReader(pdf_source)

    pages_text = []
    for page in reader.pages:
        page_text = page.extract_text()
        if page_text:
            pages_text.append(page_text)
    return "\n".join(pages_text)


def fallback_regex_extractor(text: str) -> ExtractedInvoice:
    """
    Deterministic rule-based parser for Indian B2B GST tax invoices.
    Normalizes glyphs and layout quirks without calling any remote API.
    """
    # 1. Clean currency glyphs and whitespace
    clean = text.replace("■", "").replace("₹", "")
    # Un-wrap decimals split across line breaks where second line is just decimal digits
    clean = re.sub(r"(\d+)\.\s*(\d?)\s*\n\s*(\d{1,2})(?=\s*\n|[^\d]|$)", r"\1.\2\3", clean)

    # 2. Extract Metadata
    inv_no_m = re.search(r"Invoice No:\s*([^\n\r]+)", clean)
    invoice_number = inv_no_m.group(1).strip() if inv_no_m else "UNKNOWN_INV"

    po_ref_m = re.search(r"PO Reference:\s*([^\n\r]+)", clean)
    po_number = po_ref_m.group(1).strip() if po_ref_m else None

    date_m = re.search(r"Invoice Date:\s*([^\n\r]+)", clean)
    invoice_date = date_m.group(1).strip() if date_m else "2026-01-01"

    vendor_m = re.search(r"Seller / Vendor:\s*\n\s*([^\n\r]+)", clean)
    vendor_name = vendor_m.group(1).strip() if vendor_m else "Unknown Vendor"

    gstin_m = re.search(r"GSTIN:\s*([0-9]{2}[A-Z]{5}[0-9]{4}[A-Z0-9]{4})", clean)
    vendor_gstin = gstin_m.group(1).strip() if gstin_m else None

    # 3. Extract Line Items
    # Matches index, multi-line description, HSN (6-8 digits), Qty, Unit Price, Taxable, GST %, GST Amt, Total
    line_item_pattern = re.compile(
        r"(?:^|\n)(\d+)\s*\n(.*?)\n\s*(\d{6,8})\s*\n\s*(\d+)\s*\n\s*([\d,]+\.\d{2})\s*\n\s*([\d,]+\.\d{2})\s*\n\s*([\d\.]+)%\s*\n\s*([\d,]+\.\d{2})\s*\n\s*([\d,]+\.\d{2})",
        re.DOTALL,
    )

    line_items = []
    subtotal_calc = 0.0
    tax_calc = 0.0

    for m in line_item_pattern.finditer(clean):
        _, desc_raw, hsn, qty_s, rate_s, taxable_s, gst_s, tax_amt_s, total_s = m.groups()
        clean_desc = " ".join(line.strip() for line in desc_raw.splitlines() if line.strip())

        qty = float(qty_s)
        rate = float(rate_s.replace(",", ""))
        taxable = float(taxable_s.replace(",", ""))
        gst_pct = float(gst_s)
        tax_amt = float(tax_amt_s.replace(",", ""))
        total = float(total_s.replace(",", ""))

        subtotal_calc += taxable
        tax_calc += tax_amt

        is_intra_state = vendor_gstin and vendor_gstin.startswith("29")
        line_items.append(
            LineItem(
                item_description=clean_desc,
                hsn_code=hsn,
                quantity=qty,
                unit_price=rate,
                gst_rate=gst_pct,
                taxable_amount=taxable,
                cgst_amount=round(tax_amt / 2.0, 2) if is_intra_state else 0.0,
                sgst_amount=round(tax_amt / 2.0, 2) if is_intra_state else 0.0,
                igst_amount=tax_amt if not is_intra_state else 0.0,
                total_amount=total,
            )
        )

    # 4. Extract Totals
    subtotal_m = re.search(r"Subtotal\s*\(Taxable Amount\)\s*\n\s*([\d,]+\.\d{2})", clean)
    subtotal = float(subtotal_m.group(1).replace(",", "")) if subtotal_m else round(subtotal_calc, 2)

    tax_m = re.search(r"Total Applicable GST.*?(?:IGST\))?\s*\n\s*([\d,]+\.\d{2})", clean, re.DOTALL)
    total_tax = float(tax_m.group(1).replace(",", "")) if tax_m else round(tax_calc, 2)

    grand_m = re.search(r"GRAND TOTAL.*?\n\s*([\d,]+\.\d{2})", clean, re.DOTALL)
    grand_total = float(grand_m.group(1).replace(",", "")) if grand_m else round(subtotal + total_tax, 2)

    return ExtractedInvoice(
        invoice_number=invoice_number,
        po_number=po_number,
        vendor_name=vendor_name,
        vendor_gstin=vendor_gstin,
        invoice_date=invoice_date,
        line_items=line_items,
        subtotal=subtotal,
        total_tax=total_tax,
        grand_total=grand_total,
        raw_text=clean,
    )


def detect_mime_type(file_bytes: bytes, fallback: str = "application/pdf") -> str:
    """Detects PDF, PNG, or JPEG MIME type from magic bytes."""
    if file_bytes.startswith(b"%PDF"):
        return "application/pdf"
    if file_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if file_bytes.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    return fallback


def extract_with_gemini(pdf_bytes: bytes, api_key: str, mime_type: Optional[str] = None) -> ExtractedInvoice:
    """
    Extracts invoice schema via Google Gemini Free API (gemini-2.5-flash)
    using the google-genai SDK structured output.
    """
    from google import genai
    from google.genai import types

    resolved_mime = mime_type or detect_mime_type(pdf_bytes)
    client = genai.Client(api_key=api_key)
    prompt = (
        "You are an expert Indian GST financial invoice auditor. Extract the invoice fields "
        "faithfully into the structured JSON schema. Do not calculate or alter any arithmetic; "
        "extract the raw values exactly as printed on the document."
    )

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Part.from_bytes(data=pdf_bytes, mime_type=resolved_mime),
            prompt,
        ],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=ExtractedInvoice,
            temperature=0.0,
        ),
    )

    if not response.text:
        raise ValueError("Empty response received from Gemini API.")

    return ExtractedInvoice.model_validate_json(response.text)


def extract_invoice(
    pdf_source: Union[str, Path, bytes, BytesIO],
    force_fallback: bool = False,
    api_key: Optional[str] = None,
    mime_type: Optional[str] = None,
) -> Tuple[ExtractedInvoice, str, float]:
    """
    Main extraction interface.
    Returns:
      (ExtractedInvoice, extraction_mode, latency_ms)
    """
    start_time = time.perf_counter()
    effective_api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()

    # Read bytes if given path
    pdf_bytes: Optional[bytes] = None
    if isinstance(pdf_source, (str, Path)):
        with open(pdf_source, "rb") as f:
            pdf_bytes = f.read()
    elif isinstance(pdf_source, BytesIO):
        pdf_bytes = pdf_source.getvalue()
    elif isinstance(pdf_source, bytes):
        pdf_bytes = pdf_source

    resolved_mime = mime_type or (detect_mime_type(pdf_bytes) if pdf_bytes else "application/pdf")

    # Primary Path: Gemini 2.5 Flash
    if effective_api_key and not force_fallback and pdf_bytes:
        try:
            extracted = extract_with_gemini(pdf_bytes, effective_api_key, mime_type=resolved_mime)
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return extracted, "gemini-2.5-flash", latency_ms
        except Exception as e:
            # Gracefully log warning and fall through to deterministic fallback
            print(f"[WARN] Gemini extraction failed ({e}), falling back to offline parser.")

    # Fallback Path: Deterministic pypdf + regex (PDF only)
    if resolved_mime != "application/pdf":
        raise ValueError(
            f"Image invoice ({resolved_mime}) requires GEMINI_API_KEY for multimodal vision extraction. "
            "Offline deterministic fallback supports PDF documents only."
        )

    raw_text = extract_text_from_pdf(pdf_source)
    extracted = fallback_regex_extractor(raw_text)
    latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
    return extracted, "local-deterministic-fallback", latency_ms
