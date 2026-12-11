"""
src/graph.py — LangGraph Reconciliation State Machine for LedgerGuard.

Orchestrates the autonomous audit lifecycle:
  extract_invoice -> audit_against_erp -> conditional router -> (draft_dispute_email | approve_and_log_erp)
"""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional, TypedDict, Union
from io import BytesIO

from langgraph.graph import StateGraph, END

from src.schemas import (
    AuditDiscrepancy,
    ExtractedInvoice,
    ReconciliationReport,
    ReconciliationVerdict,
)
from src.extractor import extract_invoice
from src.auditor import audit_invoice, DEFAULT_DB_PATH


class ReconciliationState(TypedDict, total=False):
    # Inputs
    pdf_source: Union[str, Path, bytes, BytesIO]
    force_fallback: bool
    api_key: Optional[str]
    mime_type: Optional[str]
    commit_to_erp: bool
    db_path: Optional[Path]

    # Extraction artifacts
    extracted_invoice: Optional[ExtractedInvoice]
    extraction_mode: str
    latency_ms: float

    # Audit artifacts
    verdict: ReconciliationVerdict
    discrepancies: List[AuditDiscrepancy]
    total_overcharge_inr: float

    # Final outputs
    dispute_draft: Optional[str]
    report: Optional[ReconciliationReport]


def extract_invoice_node(state: ReconciliationState) -> Dict[str, Any]:
    """Node 1: Extract structured invoice schema using Gemini or deterministic fallback."""
    pdf_source = state["pdf_source"]
    force_fallback = state.get("force_fallback", False)
    api_key = state.get("api_key")
    mime_type = state.get("mime_type")

    extracted, mode, latency = extract_invoice(
        pdf_source,
        force_fallback=force_fallback,
        api_key=api_key,
        mime_type=mime_type,
    )
    return {
        "extracted_invoice": extracted,
        "extraction_mode": mode,
        "latency_ms": latency,
    }


def audit_against_erp_node(state: ReconciliationState) -> Dict[str, Any]:
    """Node 2: Deterministic Python audit against data/erp.db."""
    invoice = state["extracted_invoice"]
    db_path = state.get("db_path")

    if not invoice:
        raise ValueError("Cannot audit: extracted invoice is missing.")

    verdict, discrepancies, total_overcharge = audit_invoice(invoice, db_path=db_path)
    return {
        "verdict": verdict,
        "discrepancies": discrepancies,
        "total_overcharge_inr": total_overcharge,
    }


def route_decision(state: ReconciliationState) -> str:
    """Conditional Edge: routes based on identified discrepancies."""
    discrepancies = state.get("discrepancies", [])
    if len(discrepancies) > 0:
        return "draft_dispute_email"
    return "approve_and_log_erp"


def draft_dispute_email_node(state: ReconciliationState) -> Dict[str, Any]:
    """
    Node 3a: Generates a crisp, formal B2B vendor dispute notification
    detailing line-item variances, statutory violations, and financial holds.
    """
    invoice = state["extracted_invoice"]
    discrepancies = state["discrepancies"]
    total_overcharge = state["total_overcharge_inr"]

    itemized_issues = []
    for idx, d in enumerate(discrepancies, start=1):
        item_label = f" (Item: {d.item_ref})" if d.item_ref else ""
        itemized_issues.append(
            f"{idx}. [{d.issue_type.value}]{item_label}\n"
            f"   - Expected: {d.expected_value}\n"
            f"   - Billed:   {d.actual_value}\n"
            f"   - Impact:   ₹{d.financial_impact:,.2f}\n"
            f"   - Note:     {d.message}"
        )

    issues_str = "\n\n".join(itemized_issues)

    dispute_email = (
        f"Subject: NOTICE OF PAYMENT HOLD & INVOICE DISPUTE — {invoice.invoice_number} (Ref: {invoice.po_number})\n\n"
        f"Dear Accounts Team at {invoice.vendor_name},\n\n"
        f"During automated ERP purchase order cross-verification, our finance audit system identified "
        f"{len(discrepancies)} billing discrepancy(ies) on Invoice '{invoice.invoice_number}' dated {invoice.invoice_date} "
        f"referencing Purchase Order '{invoice.po_number}'.\n\n"
        f"Disbursement has been temporarily PLACED ON HOLD pending credit note issuance or revised invoice submission.\n\n"
        f"ITEMIZED AUDIT FINDINGS:\n"
        f"----------------------------------------------------------------------\n"
        f"{issues_str}\n"
        f"----------------------------------------------------------------------\n"
        f"Total Financial Drift / Disputed Amount: ₹{total_overcharge:,.2f} INR\n\n"
        f"ACTION REQUIRED:\n"
        f"Please provide a revised tax invoice or a corresponding Credit Note for ₹{total_overcharge:,.2f} INR "
        f"aligning with the terms and statutory GST rates contracted under {invoice.po_number}.\n\n"
        f"Best regards,\n"
        f"Automated Accounts Payable & ERP Audit Team\n"
        f"LedgerGuard Enterprise Financial Systems"
    )

    report = ReconciliationReport(
        invoice_number=invoice.invoice_number,
        po_number=invoice.po_number,
        verdict=state["verdict"],
        confidence_score=0.95 if state["extraction_mode"] == "gemini-2.5-flash" else 1.0,
        is_duplicate=any(d.issue_type.value == "DUPLICATE_INVOICE" for d in discrepancies),
        discrepancies=discrepancies,
        total_discrepancy_amount=total_overcharge,
        dispute_draft=dispute_email,
        extracted_data=invoice,
        telemetry={
            "extraction_mode": state["extraction_mode"],
            "latency_ms": state["latency_ms"],
            "findings_count": len(discrepancies),
        },
    )

    return {"dispute_draft": dispute_email, "report": report}


def approve_and_log_erp_node(state: ReconciliationState) -> Dict[str, Any]:
    """
    Node 3b: Invoices with 0 discrepancies are automatically approved and logged
    into processed_invoices in SQLite data/erp.db (when commit_to_erp is True).
    """
    invoice = state["extracted_invoice"]
    db_path = state.get("db_path") or DEFAULT_DB_PATH
    commit_to_erp = state.get("commit_to_erp", True)

    if commit_to_erp:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT OR REPLACE INTO processed_invoices 
                (invoice_number, po_number, vendor_gstin, invoice_date, total_amount, reconciliation_status, findings_json)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    invoice.invoice_number,
                    invoice.po_number or "N/A",
                    invoice.vendor_gstin or "N/A",
                    invoice.invoice_date,
                    invoice.grand_total,
                    "APPROVED",
                    json.dumps({"status": "Clean reconciliation. Fully matched ERP PO."}),
                ),
            )
            conn.commit()
        finally:
            conn.close()

    report = ReconciliationReport(
        invoice_number=invoice.invoice_number,
        po_number=invoice.po_number,
        verdict=state["verdict"],
        confidence_score=1.0,
        is_duplicate=False,
        discrepancies=[],
        total_discrepancy_amount=0.0,
        dispute_draft=None,
        extracted_data=invoice,
        telemetry={
            "extraction_mode": state["extraction_mode"],
            "latency_ms": state["latency_ms"],
            "findings_count": 0,
        },
    )

    return {"dispute_draft": None, "report": report}


def build_reconciliation_graph() -> Any:
    """Builds and compiles the LangGraph state machine."""
    workflow = StateGraph(ReconciliationState)

    workflow.add_node("extract_invoice", extract_invoice_node)
    workflow.add_node("audit_against_erp", audit_against_erp_node)
    workflow.add_node("draft_dispute_email", draft_dispute_email_node)
    workflow.add_node("approve_and_log_erp", approve_and_log_erp_node)

    workflow.set_entry_point("extract_invoice")
    workflow.add_edge("extract_invoice", "audit_against_erp")

    workflow.add_conditional_edges(
        "audit_against_erp",
        route_decision,
        {
            "draft_dispute_email": "draft_dispute_email",
            "approve_and_log_erp": "approve_and_log_erp",
        },
    )

    workflow.add_edge("draft_dispute_email", END)
    workflow.add_edge("approve_and_log_erp", END)

    return workflow.compile()


# Global compiled workflow instance
reconciliation_pipeline = build_reconciliation_graph()


def run_pipeline(
    pdf_source: Union[str, Path, bytes, BytesIO],
    force_fallback: bool = False,
    api_key: Optional[str] = None,
    mime_type: Optional[str] = None,
    commit_to_erp: bool = True,
    db_path: Optional[Path] = None,
) -> ReconciliationReport:
    """Convenience execution wrapper for API & UI callers."""
    initial_state: ReconciliationState = {
        "pdf_source": pdf_source,
        "force_fallback": force_fallback,
        "api_key": api_key,
        "mime_type": mime_type,
        "commit_to_erp": commit_to_erp,
        "db_path": db_path,
    }
    final_state = reconciliation_pipeline.invoke(initial_state)
    return final_state["report"]
