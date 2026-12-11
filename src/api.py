"""
src/api.py — FastAPI REST Service for LedgerGuard.

Provides REST endpoints for invoice reconciliation, PO inspection,
sample invoice loading, and ERP database telemetry.
"""

import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from src.auditor import DEFAULT_DB_PATH
from src.graph import run_pipeline
from src.schemas import ReconciliationReport
from scripts.seed_data import reset_erp_database

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_INVOICES_DIR = ROOT_DIR / "sample_invoices"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

app = FastAPI(
    title="LedgerGuard API",
    description="Autonomous Invoice, GST & ERP Purchase-Order Reconciliation Engine",
    version="1.0.0",
)

# CORS middleware for development Vite server (http://localhost:5173) and production
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> Dict[str, Any]:
    """Returns engine health, database availability, and LLM configuration."""
    db_ok = DEFAULT_DB_PATH.exists()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    return {
        "status": "healthy",
        "service": "LedgerGuard",
        "version": "1.0.0",
        "database_connected": db_ok,
        "gemini_api_configured": bool(gemini_key),
        "default_mode": "gemini-2.5-flash" if bool(gemini_key) else "local-deterministic-fallback",
    }


@app.get("/purchase-orders")
def list_purchase_orders() -> List[Dict[str, Any]]:
    """Lists all active and fulfilled Purchase Orders with line items from SQLite ERP."""
    if not DEFAULT_DB_PATH.exists():
        raise HTTPException(status_code=500, detail="ERP database not initialized.")

    conn = sqlite3.connect(DEFAULT_DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM purchase_orders ORDER BY po_number ASC")
        pos = [dict(row) for row in cursor.fetchall()]

        for po in pos:
            cursor.execute(
                "SELECT * FROM po_line_items WHERE po_number = ? ORDER BY id ASC",
                (po["po_number"],),
            )
            po["line_items"] = [dict(row) for row in cursor.fetchall()]

        return pos
    finally:
        conn.close()


@app.get("/sample-invoices")
def list_sample_invoices() -> List[Dict[str, Any]]:
    """Returns catalog of pre-seeded test invoices for one-click testing."""
    samples = [
        {
            "filename": "INV-1001_clean.pdf",
            "invoice_number": "INV-1001",
            "po_number": "PO-2026-01",
            "vendor": "InfraTech Cloud Solutions Pvt Ltd",
            "category": "Clean Invoice",
            "status": "EXPECTED: APPROVED",
            "description": "IT Hardware Supplies (Laptops & 4K Monitors). Exact match with PO.",
            "is_clean": True,
        },
        {
            "filename": "INV-1002_clean.pdf",
            "invoice_number": "INV-1002",
            "po_number": "PO-2026-02",
            "vendor": "ErgoDesign Workspaces LLP",
            "category": "Clean Invoice",
            "status": "EXPECTED: APPROVED",
            "description": "Office Furniture (Mesh Chairs & Standing Desks). Exact match with PO.",
            "is_clean": True,
        },
        {
            "filename": "INV-1003_clean.pdf",
            "invoice_number": "INV-1003",
            "po_number": "PO-2026-03",
            "vendor": "Apex Print & Paper Supplies",
            "category": "Clean Invoice",
            "status": "EXPECTED: APPROVED",
            "description": "Paper & Printing Supplies (5% GST). Exact match with PO.",
            "is_clean": True,
        },
        {
            "filename": "INV-1004_price_hike.pdf",
            "invoice_number": "INV-1004",
            "po_number": "PO-2026-04",
            "vendor": "Apex Logistics & Server Supplies",
            "category": "Tampered Invoice",
            "status": "EXPECTED: FLAGGED",
            "description": "Unit-Price Drift: Cat6 Patch Cable inflated by +₹450/unit (+₹5,310 total overcharge).",
            "is_clean": False,
        },
        {
            "filename": "INV-1005_gst_mismatch.pdf",
            "invoice_number": "INV-1005",
            "po_number": "PO-2026-05",
            "vendor": "Zenith Industrial Modular Solutions",
            "category": "Tampered Invoice",
            "status": "EXPECTED: FLAGGED",
            "description": "GST Slab Violation: Contracted at 12% GST, but billed at 18% (+₹9,480 tax leakage).",
            "is_clean": False,
        },
        {
            "filename": "INV-1006_phantom_item.pdf",
            "invoice_number": "INV-1006",
            "po_number": "PO-2026-06",
            "vendor": "CyberShield Security Hardware",
            "category": "Tampered Invoice",
            "status": "EXPECTED: FLAGGED",
            "description": "Double Threat: Billed ₹14,750 unapproved phantom surcharge + duplicate historical invoice ID.",
            "is_clean": False,
        },
    ]
    return samples


@app.get("/sample-invoices/{filename}")
def get_sample_invoice_file(filename: str) -> FileResponse:
    """Streams a pre-seeded sample invoice PDF."""
    file_path = SAMPLE_INVOICES_DIR / filename
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Sample invoice not found.")
    return FileResponse(file_path, media_type="application/pdf", filename=filename)


@app.get("/erp/tables")
def get_erp_tables() -> Dict[str, Any]:
    """Returns current state of all three ERP SQLite tables for Tab 2 explorer."""
    if not DEFAULT_DB_PATH.exists():
        raise HTTPException(status_code=500, detail="ERP database not initialized.")

    conn = sqlite3.connect(DEFAULT_DB_PATH)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    try:
        cursor.execute("SELECT * FROM purchase_orders ORDER BY po_number ASC")
        pos = [dict(r) for r in cursor.fetchall()]

        cursor.execute("SELECT * FROM po_line_items ORDER BY po_number, id ASC")
        lines = [dict(r) for r in cursor.fetchall()]

        cursor.execute("SELECT * FROM processed_invoices ORDER BY processed_at DESC")
        processed = [dict(r) for r in cursor.fetchall()]

        return {
            "purchase_orders": pos,
            "po_line_items": lines,
            "processed_invoices": processed,
        }
    finally:
        conn.close()


@app.post("/erp/reset")
def reset_erp_endpoint() -> Dict[str, Any]:
    """Resets data/erp.db back to the initial clean seeded state."""
    reset_erp_database(DEFAULT_DB_PATH)
    return {"status": "reset", "message": "ERP database restored to clean initial seed state."}


@app.post("/reconcile", response_model=ReconciliationReport)
async def reconcile_invoice(
    file: UploadFile = File(...),
    gemini_api_key: Optional[str] = Form(None),
    commit_to_erp: bool = Form(True),
) -> ReconciliationReport:
    """
    Primary audit endpoint:
    Accepts uploaded PDF/image invoice, executes LangGraph state machine,
    and returns full ReconciliationReport with audit verdicts and dispute drafts.
    """
    try:
        file_bytes = await file.read()
        if not file_bytes:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")

        # Infer MIME type if provided cleanly
        mime_type = None
        if file.content_type in ("application/pdf", "image/png", "image/jpeg"):
            mime_type = file.content_type

        # If user passed custom gemini_api_key, use it; otherwise use environment or fallback
        report = run_pipeline(
            pdf_source=file_bytes,
            force_fallback=False,
            api_key=gemini_api_key if gemini_api_key else None,
            mime_type=mime_type,
            commit_to_erp=commit_to_erp,
        )
        return report
    except ValueError as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Reconciliation error: {str(e)}")


# Mount static production build from frontend/dist if available
if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_frontend_spa(full_path: str):
        # Serve exact file if it exists in dist (e.g., vite.svg, favicon)
        target = FRONTEND_DIST / full_path
        if target.exists() and target.is_file():
            return FileResponse(target)
        # Fallback to index.html for React SPA client-side routing
        return FileResponse(FRONTEND_DIST / "index.html")
