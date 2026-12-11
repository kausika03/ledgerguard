"""
Pydantic v2 schemas for LedgerGuard financial reconciliation agent.
Enforces strict typing, positive numbers, and deterministic validation.
"""

from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AuditSeverity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class IssueType(str, Enum):
    PRICE_MISMATCH = "PRICE_MISMATCH"
    GST_SLAB_MISMATCH = "GST_SLAB_MISMATCH"
    PHANTOM_ITEM = "PHANTOM_ITEM"
    DUPLICATE_INVOICE = "DUPLICATE_INVOICE"
    MATH_ERROR = "MATH_ERROR"
    PO_NOT_FOUND = "PO_NOT_FOUND"
    QUANTITY_MISMATCH = "QUANTITY_MISMATCH"
    VENDOR_MISMATCH = "VENDOR_MISMATCH"


class ReconciliationVerdict(str, Enum):
    APPROVED = "APPROVED"
    FLAGGED = "FLAGGED"
    REJECTED = "REJECTED"


class LineItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    item_description: str = Field(..., description="Description or product name of the billed item")
    hsn_code: Optional[str] = Field(None, description="HSN/SAC code if present")
    quantity: float = Field(..., gt=0, description="Quantity delivered or billed (must be > 0)")
    unit_price: float = Field(..., ge=0, description="Rate or unit price per item in INR")
    gst_rate: float = Field(..., ge=0, description="Applicable statutory GST percentage (e.g. 5, 12, 18, 28)")
    taxable_amount: float = Field(..., ge=0, description="Net taxable amount (quantity * unit_price)")
    cgst_amount: Optional[float] = Field(0.0, ge=0, description="Central GST amount")
    sgst_amount: Optional[float] = Field(0.0, ge=0, description="State GST amount")
    igst_amount: Optional[float] = Field(0.0, ge=0, description="Integrated GST amount")
    total_amount: float = Field(..., ge=0, description="Gross total for this line item")

    @field_validator("taxable_amount", "total_amount", "unit_price", mode="before")
    @classmethod
    def round_currency(cls, v: Any) -> float:
        if v is not None:
            return round(float(v), 2)
        return 0.0


class ExtractedInvoice(BaseModel):
    model_config = ConfigDict(extra="ignore")

    invoice_number: str = Field(..., description="Vendor invoice identifier (e.g. INV-1001)")
    po_number: Optional[str] = Field(None, description="Referenced Purchase Order number (e.g. PO-2026-01)")
    vendor_name: str = Field(..., description="Legal vendor entity name")
    vendor_gstin: Optional[str] = Field(None, description="15-character Indian GST identification number")
    invoice_date: str = Field(..., description="Invoice issue date in YYYY-MM-DD or DD-MM-YYYY format")
    line_items: List[LineItem] = Field(default_factory=list, description="Extracted line items")
    subtotal: float = Field(0.0, ge=0, description="Sum of taxable line item values")
    total_tax: float = Field(0.0, ge=0, description="Total GST charged across line items")
    grand_total: float = Field(..., ge=0, description="Total payable invoice amount in INR")
    raw_text: Optional[str] = Field(None, description="Raw extracted text if parsed from OCR/fallback")

    @field_validator("subtotal", "total_tax", "grand_total", mode="before")
    @classmethod
    def round_totals(cls, v: Any) -> float:
        if v is not None:
            return round(float(v), 2)
        return 0.0


class AuditDiscrepancy(BaseModel):
    model_config = ConfigDict(extra="ignore")

    severity: AuditSeverity = Field(..., description="Severity level: CRITICAL, WARNING, INFO")
    issue_type: IssueType = Field(..., description="Classification category of the discrepancy")
    field: str = Field(..., description="Field name where discrepancy occurred (e.g. unit_price, gst_rate)")
    item_ref: Optional[str] = Field(None, description="Line item description or reference ID")
    expected_value: Any = Field(..., description="Expected value according to ERP PO or statutory rule")
    actual_value: Any = Field(..., description="Actual value extracted from vendor invoice")
    financial_impact: float = Field(0.0, description="Monetary delta or overcharge in INR")
    message: str = Field(..., description="Human-readable explanation of the discrepancy")


# Backwards compatibility alias for AuditFinding
AuditFinding = AuditDiscrepancy


class ReconciliationReport(BaseModel):
    model_config = ConfigDict(extra="ignore")

    invoice_number: str = Field(..., description="Processed invoice identifier")
    po_number: Optional[str] = Field(None, description="Matched ERP purchase order number")
    verdict: ReconciliationVerdict = Field(..., description="Final audit status: APPROVED, FLAGGED, REJECTED")
    confidence_score: float = Field(1.0, ge=0.0, le=1.0, description="Extraction confidence score")
    is_duplicate: bool = Field(False, description="Flag indicating if invoice was previously processed")
    discrepancies: List[AuditDiscrepancy] = Field(
        default_factory=list, description="List of identified discrepancies"
    )
    total_discrepancy_amount: float = Field(0.0, description="Total cumulative financial overcharge or drift")
    dispute_draft: Optional[str] = Field(None, description="Auto-generated formal vendor dispute email")
    extracted_data: Optional[ExtractedInvoice] = Field(None, description="Normalized extracted invoice payload")
    telemetry: Dict[str, Any] = Field(default_factory=dict, description="Execution metrics (latency_ms, parser, cost)")

    @property
    def findings(self) -> List[AuditDiscrepancy]:
        """Convenience property for compatibility with SPEC.md terminology."""
        return self.discrepancies
