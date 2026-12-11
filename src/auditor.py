"""
src/auditor.py — Deterministic Financial Reconciliation Engine.

Performs 100% deterministic arithmetic, GST slab verification, duplicate detection,
and PO line-item cross-checking against data/erp.db with zero LLM math.
"""

import sqlite3
from pathlib import Path
from typing import List, Optional, Tuple, Dict, Any

from src.schemas import (
    AuditDiscrepancy,
    AuditSeverity,
    ExtractedInvoice,
    IssueType,
    LineItem,
    ReconciliationVerdict,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = ROOT_DIR / "data" / "erp.db"


def get_db_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    path = db_path or DEFAULT_DB_PATH
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_str(s: str) -> str:
    """Normalizes string for robust matching."""
    return "".join(e for e in s.lower() if e.isalnum())


def match_line_item(inv_item: LineItem, po_items: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """
    Finds the matching PO line item using HSN code first, then normalized description.
    """
    # 1. Exact HSN match
    if inv_item.hsn_code:
        for p in po_items:
            if p.get("hsn_code") and p["hsn_code"].strip() == inv_item.hsn_code.strip():
                return p

    # 2. Normalized description matching
    inv_desc_norm = normalize_str(inv_item.item_description)
    for p in po_items:
        po_desc_norm = normalize_str(p["item_description"])
        if inv_desc_norm in po_desc_norm or po_desc_norm in inv_desc_norm:
            return p

    return None


def audit_invoice(
    invoice: ExtractedInvoice,
    db_path: Optional[Path] = None,
) -> Tuple[ReconciliationVerdict, List[AuditDiscrepancy], float]:
    """
    Executes all deterministic checks on the extracted invoice.
    Returns:
      (verdict, list_of_discrepancies, total_overcharge_inr)
    """
    discrepancies: List[AuditDiscrepancy] = []
    conn = get_db_connection(db_path)
    cursor = conn.cursor()

    inv_number = invoice.invoice_number.strip()
    po_number = invoice.po_number.strip() if invoice.po_number else None

    try:
        # Check 1: Duplicate Invoice Check
        cursor.execute(
            "SELECT invoice_number, reconciliation_status, total_amount FROM processed_invoices WHERE invoice_number = ?",
            (inv_number,),
        )
        dup_row = cursor.fetchone()
        if dup_row:
            discrepancies.append(
                AuditDiscrepancy(
                    severity=AuditSeverity.CRITICAL,
                    issue_type=IssueType.DUPLICATE_INVOICE,
                    field="invoice_number",
                    item_ref=inv_number,
                    expected_value="Unique un-submitted invoice",
                    actual_value=f"Duplicate invoice ID '{inv_number}' (Status: {dup_row['reconciliation_status']})",
                    financial_impact=invoice.grand_total,
                    message=(
                        f"Invoice ID '{inv_number}' was already processed previously in ERP "
                        f"with status {dup_row['reconciliation_status']}. High risk of duplicate disbursement."
                    ),
                )
            )

        # Check 2: PO Existence Check
        if not po_number:
            discrepancies.append(
                AuditDiscrepancy(
                    severity=AuditSeverity.CRITICAL,
                    issue_type=IssueType.PO_NOT_FOUND,
                    field="po_number",
                    expected_value="Valid PO Reference",
                    actual_value="None",
                    financial_impact=invoice.grand_total,
                    message="Invoice does not reference any Purchase Order.",
                )
            )
            total_overcharge = round(sum(d.financial_impact for d in discrepancies), 2)
            return ReconciliationVerdict.FLAGGED, discrepancies, total_overcharge

        cursor.execute(
            "SELECT * FROM purchase_orders WHERE po_number = ?",
            (po_number,),
        )
        po_row = cursor.fetchone()
        if not po_row:
            discrepancies.append(
                AuditDiscrepancy(
                    severity=AuditSeverity.CRITICAL,
                    issue_type=IssueType.PO_NOT_FOUND,
                    field="po_number",
                    expected_value="Existing PO in ERP",
                    actual_value=po_number,
                    financial_impact=invoice.grand_total,
                    message=f"Purchase Order '{po_number}' does not exist in the ERP system.",
                )
            )
            total_overcharge = round(sum(d.financial_impact for d in discrepancies), 2)
            return ReconciliationVerdict.FLAGGED, discrepancies, total_overcharge

        po = dict(po_row)

        # Check 2b: Guard against empty line items
        if not invoice.line_items:
            discrepancies.append(
                AuditDiscrepancy(
                    severity=AuditSeverity.CRITICAL,
                    issue_type=IssueType.MATH_ERROR,
                    field="line_items",
                    expected_value="At least 1 billed line item",
                    actual_value="0 extracted line items",
                    financial_impact=invoice.grand_total,
                    message="No line items could be extracted from the invoice for PO reconciliation.",
                )
            )
            total_overcharge = round(sum(d.financial_impact for d in discrepancies), 2)
            return ReconciliationVerdict.FLAGGED, discrepancies, total_overcharge

        # Check 3: Vendor GSTIN Verification
        if invoice.vendor_gstin and po.get("vendor_gstin"):
            if invoice.vendor_gstin.strip().upper() != po["vendor_gstin"].strip().upper():
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.WARNING,
                        issue_type=IssueType.VENDOR_MISMATCH,
                        field="vendor_gstin",
                        expected_value=po["vendor_gstin"],
                        actual_value=invoice.vendor_gstin,
                        financial_impact=0.0,
                        message=(
                            f"Vendor GSTIN on invoice ({invoice.vendor_gstin}) does not match "
                            f"the approved PO vendor GSTIN ({po['vendor_gstin']})."
                        ),
                    )
                )

        # Check 4: Fetch PO Line Items
        cursor.execute(
            "SELECT * FROM po_line_items WHERE po_number = ?",
            (po_number,),
        )
        po_items = [dict(row) for row in cursor.fetchall()]

        # Check 5: Line-by-Line Item Verification
        calculated_subtotal = 0.0
        calculated_tax = 0.0

        for inv_item in invoice.line_items:
            # (a) Line item internal arithmetic check: taxable = qty * unit_price
            expected_taxable = round(inv_item.quantity * inv_item.unit_price, 2)
            if abs(inv_item.taxable_amount - expected_taxable) > 0.05:
                math_diff = round(inv_item.taxable_amount - expected_taxable, 2)
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.MATH_ERROR,
                        field="taxable_amount",
                        item_ref=inv_item.item_description,
                        expected_value=f"₹{expected_taxable:,.2f}",
                        actual_value=f"₹{inv_item.taxable_amount:,.2f}",
                        financial_impact=max(0.0, math_diff),
                        message=(
                            f"Line arithmetic error on '{inv_item.item_description}': "
                            f"{inv_item.quantity} units @ ₹{inv_item.unit_price:,.2f} = ₹{expected_taxable:,.2f}, "
                            f"but billed taxable amount is ₹{inv_item.taxable_amount:,.2f}."
                        ),
                    )
                )

            # (b) GST tax calculation check: tax = taxable * (gst_rate / 100)
            expected_line_tax = round(inv_item.taxable_amount * (inv_item.gst_rate / 100.0), 2)
            billed_line_tax = round(inv_item.cgst_amount + inv_item.sgst_amount + inv_item.igst_amount, 2)
            if billed_line_tax > 0 and abs(billed_line_tax - expected_line_tax) > 0.05:
                tax_diff = round(billed_line_tax - expected_line_tax, 2)
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.MATH_ERROR,
                        field="gst_amount",
                        item_ref=inv_item.item_description,
                        expected_value=f"₹{expected_line_tax:,.2f}",
                        actual_value=f"₹{billed_line_tax:,.2f}",
                        financial_impact=max(0.0, tax_diff),
                        message=(
                            f"GST calculation mismatch on '{inv_item.item_description}': "
                            f"{inv_item.gst_rate}% on ₹{inv_item.taxable_amount:,.2f} = ₹{expected_line_tax:,.2f}, "
                            f"but billed tax is ₹{billed_line_tax:,.2f}."
                        ),
                    )
                )

            calculated_subtotal += inv_item.taxable_amount
            calculated_tax += expected_line_tax

            # (b2) Line total arithmetic check: total_amount = taxable + expected_line_tax
            expected_line_total = round(inv_item.taxable_amount + expected_line_tax, 2)
            if abs(inv_item.total_amount - expected_line_total) > 0.05:
                line_total_diff = round(inv_item.total_amount - expected_line_total, 2)
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.MATH_ERROR,
                        field="total_amount",
                        item_ref=inv_item.item_description,
                        expected_value=f"₹{expected_line_total:,.2f}",
                        actual_value=f"₹{inv_item.total_amount:,.2f}",
                        financial_impact=max(0.0, line_total_diff),
                        message=(
                            f"Line total mismatch on '{inv_item.item_description}': "
                            f"₹{inv_item.taxable_amount:,.2f} + ₹{expected_line_tax:,.2f} tax = ₹{expected_line_total:,.2f}, "
                            f"but line total billed is ₹{inv_item.total_amount:,.2f}."
                        ),
                    )
                )

            # (c) Cross-check against PO Line Item
            po_match = match_line_item(inv_item, po_items)
            if not po_match:
                # Phantom unapproved line item!
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.PHANTOM_ITEM,
                        field="line_items",
                        item_ref=inv_item.item_description,
                        expected_value="Item contracted on PO",
                        actual_value=f"Unapproved item: '{inv_item.item_description}' (HSN: {inv_item.hsn_code})",
                        financial_impact=inv_item.total_amount,
                        message=(
                            f"Phantom line item detected: '{inv_item.item_description}' was not found "
                            f"on Purchase Order {invoice.po_number}. Billed amount ₹{inv_item.total_amount:,.2f} is unauthorized."
                        ),
                    )
                )
                continue

            # (d) Quantity Over-delivery / Over-billing Check
            if inv_item.quantity > po_match["quantity"]:
                excess_qty = inv_item.quantity - po_match["quantity"]
                overbill_amt = round(
                    excess_qty * po_match["unit_price"] * (1 + po_match["gst_rate"] / 100.0), 2
                )
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.QUANTITY_MISMATCH,
                        field="quantity",
                        item_ref=inv_item.item_description,
                        expected_value=f"{po_match['quantity']} units",
                        actual_value=f"{inv_item.quantity} units",
                        financial_impact=overbill_amt,
                        message=(
                            f"Quantity overage on '{inv_item.item_description}': Contracted PO allows "
                            f"{po_match['quantity']} units, but invoice billed {inv_item.quantity} units "
                            f"(+{excess_qty} units overage, financial impact: ₹{overbill_amt:,.2f})."
                        ),
                    )
                )

            # (e) Unit Price Drift Check
            price_drift = round(inv_item.unit_price - po_match["unit_price"], 2)
            if abs(price_drift) >= 0.01:
                price_overcharge = (
                    round(price_drift * inv_item.quantity * (1 + inv_item.gst_rate / 100.0), 2)
                    if price_drift > 0
                    else 0.0
                )
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.PRICE_MISMATCH,
                        field="unit_price",
                        item_ref=inv_item.item_description,
                        expected_value=f"₹{po_match['unit_price']:,.2f}",
                        actual_value=f"₹{inv_item.unit_price:,.2f}",
                        financial_impact=price_overcharge,
                        message=(
                            f"Unit price drift on '{inv_item.item_description}': Contracted PO rate is "
                            f"₹{po_match['unit_price']:,.2f}, but vendor billed ₹{inv_item.unit_price:,.2f} "
                            f"(+₹{price_drift:,.2f}/unit drift, total overcharge: ₹{price_overcharge:,.2f})."
                        ),
                    )
                )

            # (f) Statutory GST Slab Verification Check
            gst_rate_diff = round(inv_item.gst_rate - po_match["gst_rate"], 2)
            if abs(gst_rate_diff) >= 0.01:
                tax_overcharge = (
                    round(inv_item.taxable_amount * (gst_rate_diff / 100.0), 2)
                    if gst_rate_diff > 0
                    else 0.0
                )
                discrepancies.append(
                    AuditDiscrepancy(
                        severity=AuditSeverity.CRITICAL,
                        issue_type=IssueType.GST_SLAB_MISMATCH,
                        field="gst_rate",
                        item_ref=inv_item.item_description,
                        expected_value=f"{po_match['gst_rate']:.1f}%",
                        actual_value=f"{inv_item.gst_rate:.1f}%",
                        financial_impact=tax_overcharge,
                        message=(
                            f"Incorrect GST slab on '{inv_item.item_description}': Contracted statutory rate "
                            f"is {po_match['gst_rate']:.1f}%, but invoice charged {inv_item.gst_rate:.1f}% "
                            f"(Tax overcharge: ₹{tax_overcharge:,.2f})."
                        ),
                    )
                )

        # Check 6: Grand Total Recalculation Check
        computed_grand_total = round(calculated_subtotal + calculated_tax, 2)
        if abs(invoice.grand_total - computed_grand_total) > 0.05:
            grand_diff = round(invoice.grand_total - computed_grand_total, 2)
            discrepancies.append(
                AuditDiscrepancy(
                    severity=AuditSeverity.CRITICAL,
                    issue_type=IssueType.MATH_ERROR,
                    field="grand_total",
                    expected_value=f"₹{computed_grand_total:,.2f}",
                    actual_value=f"₹{invoice.grand_total:,.2f}",
                    financial_impact=max(0.0, grand_diff),
                    message=(
                        f"Invoice grand total arithmetic mismatch: Recomputed sum of items is ₹{computed_grand_total:,.2f}, "
                        f"but invoice billed ₹{invoice.grand_total:,.2f} (Discrepancy: ₹{grand_diff:,.2f})."
                    ),
                )
            )

        # Calculate total monetary overcharge
        total_overcharge_inr = round(sum(d.financial_impact for d in discrepancies), 2)
        verdict = ReconciliationVerdict.APPROVED if len(discrepancies) == 0 else ReconciliationVerdict.FLAGGED

        return verdict, discrepancies, total_overcharge_inr

    finally:
        conn.close()
