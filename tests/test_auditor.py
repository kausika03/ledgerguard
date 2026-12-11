"""
tests/test_auditor.py — Comprehensive unit & integration tests for LedgerGuard.

Covers:
  1. All 6 sample PDFs (3 clean, 3 tampered) against deterministic auditor & LangGraph pipeline.
  2. Idempotent sample preview mode (commit_to_erp=False) vs persistent ERP commit (commit_to_erp=True).
  3. Duplicate invoice detection on resubmission.
  4. Edge cases: quantity overage, nonexistent PO, missing PO, line/grand math tampering,
     vendor GSTIN mismatch, empty line-items guard, partial quantity delivery, and image upload offline error.
  5. FastAPI REST API integration tests (/health, /purchase-orders, /sample-invoices, /erp/tables, /reconcile, /erp/reset).
"""

import shutil
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from scripts.seed_data import reset_erp_database
from src.auditor import audit_invoice, DEFAULT_DB_PATH
from src.extractor import detect_mime_type, extract_invoice
from src.graph import run_pipeline
from src.schemas import ExtractedInvoice, IssueType, LineItem, ReconciliationVerdict

ROOT_DIR = Path(__file__).resolve().parent.parent
SAMPLE_DIR = ROOT_DIR / "sample_invoices"


@pytest.fixture
def fresh_db(tmp_path: Path) -> Path:
    """Seeds an isolated clean SQLite ERP database in tmp_path (independent of runtime DB)."""
    test_db = tmp_path / "test_erp.db"
    reset_erp_database(test_db)
    return test_db


class TestCleanInvoices:
    """Verifies that clean matching invoices are APPROVED with 0 discrepancies."""

    def test_inv_1001_clean(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1001_clean.pdf"
        assert pdf_path.exists(), f"Sample PDF missing: {pdf_path}"

        inv, mode, lat = extract_invoice(pdf_path, force_fallback=True)
        assert inv.invoice_number == "INV-1001"
        assert inv.po_number == "PO-2026-01"
        assert len(inv.line_items) == 2
        assert inv.grand_total == 1026600.00

        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.APPROVED
        assert len(discrepancies) == 0
        assert overcharge == 0.0

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.APPROVED
        assert len(report.discrepancies) == 0
        assert report.total_discrepancy_amount == 0.0
        assert report.dispute_draft is None

    def test_inv_1002_clean(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1002_clean.pdf"
        assert pdf_path.exists()

        inv, mode, lat = extract_invoice(pdf_path, force_fallback=True)
        assert inv.invoice_number == "INV-1002"
        assert inv.po_number == "PO-2026-02"
        assert len(inv.line_items) == 2
        assert inv.grand_total == 515200.00

        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.APPROVED
        assert len(discrepancies) == 0
        assert overcharge == 0.0

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.APPROVED
        assert len(report.discrepancies) == 0

    def test_inv_1003_clean(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1003_clean.pdf"
        assert pdf_path.exists()

        inv, mode, lat = extract_invoice(pdf_path, force_fallback=True)
        assert inv.invoice_number == "INV-1003"
        assert inv.po_number == "PO-2026-03"
        assert len(inv.line_items) == 2
        assert inv.grand_total == 83475.00

        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.APPROVED
        assert len(discrepancies) == 0
        assert overcharge == 0.0

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.APPROVED
        assert len(report.discrepancies) == 0

    def test_sample_preview_mode_is_repeatable(self, fresh_db: Path):
        """Sample preview (commit_to_erp=False) must stay APPROVED on repeated clicks."""
        pdf_path = SAMPLE_DIR / "INV-1001_clean.pdf"
        for _ in range(3):
            report = run_pipeline(pdf_path, force_fallback=True, commit_to_erp=False, db_path=fresh_db)
            assert report.verdict == ReconciliationVerdict.APPROVED
            assert len(report.discrepancies) == 0

    def test_resubmission_triggers_duplicate_flag(self, fresh_db: Path):
        """Custom upload (commit_to_erp=True) approves 1st submission and flags 2nd as duplicate."""
        pdf_path = SAMPLE_DIR / "INV-1001_clean.pdf"
        first = run_pipeline(pdf_path, force_fallback=True, commit_to_erp=True, db_path=fresh_db)
        assert first.verdict == ReconciliationVerdict.APPROVED

        second = run_pipeline(pdf_path, force_fallback=True, commit_to_erp=True, db_path=fresh_db)
        assert second.verdict == ReconciliationVerdict.FLAGGED
        assert second.is_duplicate is True
        assert any(d.issue_type == IssueType.DUPLICATE_INVOICE for d in second.discrepancies)


class TestTamperedInvoices:
    """Verifies that tampered invoices are FLAGGED with exact caught discrepancies."""

    def test_inv_1004_price_hike(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1004_price_hike.pdf"
        assert pdf_path.exists()

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.FLAGGED
        assert len(report.discrepancies) == 1
        assert report.total_discrepancy_amount == 5310.00

        issue = report.discrepancies[0]
        assert issue.issue_type == IssueType.PRICE_MISMATCH
        assert "Cat6 UTP Patch Cable" in issue.item_ref
        assert "₹1,500.00" in issue.expected_value
        assert "₹1,950.00" in issue.actual_value
        assert issue.financial_impact == 5310.00
        assert report.dispute_draft is not None
        assert "INV-1004" in report.dispute_draft
        assert "₹5,310.00" in report.dispute_draft

    def test_inv_1005_gst_mismatch(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1005_gst_mismatch.pdf"
        assert pdf_path.exists()

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.FLAGGED
        assert len(report.discrepancies) == 2

        gst_issues = [d for d in report.discrepancies if d.issue_type == IssueType.GST_SLAB_MISMATCH]
        assert len(gst_issues) == 2
        for g in gst_issues:
            assert g.expected_value == "12.0%"
            assert g.actual_value == "18.0%"

        assert report.total_discrepancy_amount == 9480.00
        assert report.dispute_draft is not None
        assert "₹9,480.00" in report.dispute_draft

    def test_inv_1006_phantom_item_and_duplicate(self, fresh_db: Path):
        pdf_path = SAMPLE_DIR / "INV-1006_phantom_item.pdf"
        assert pdf_path.exists()

        report = run_pipeline(pdf_path, force_fallback=True, db_path=fresh_db)
        assert report.verdict == ReconciliationVerdict.FLAGGED

        assert report.is_duplicate is True
        dup_issues = [d for d in report.discrepancies if d.issue_type == IssueType.DUPLICATE_INVOICE]
        assert len(dup_issues) == 1

        phantom_issues = [d for d in report.discrepancies if d.issue_type == IssueType.PHANTOM_ITEM]
        assert len(phantom_issues) == 1
        phantom = phantom_issues[0]
        assert "Unscheduled Priority Express Delivery" in phantom.item_ref
        assert phantom.financial_impact == 14750.00

        assert report.dispute_draft is not None
        assert "DUPLICATE_INVOICE" in report.dispute_draft
        assert "PHANTOM_ITEM" in report.dispute_draft


class TestAuditorEdgeCases:
    """Tests deterministic math checks, boundary cases, and schema guards."""

    def test_quantity_overage_flagged(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-QTY",
            po_number="PO-2026-01",
            vendor_name="InfraTech Cloud Solutions Pvt Ltd",
            vendor_gstin="29AABCU9603R1ZM",
            invoice_date="2026-02-01",
            line_items=[
                LineItem(
                    item_description="Dell Latitude 5440 Enterprise Laptop",
                    hsn_code="84713010",
                    quantity=12,  # PO allows 10
                    unit_price=65000.0,
                    gst_rate=18.0,
                    taxable_amount=780000.0,
                    cgst_amount=70200.0,
                    sgst_amount=70200.0,
                    total_amount=920400.0,
                )
            ],
            subtotal=780000.0,
            total_tax=140400.0,
            grand_total=920400.0,
        )
        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.FLAGGED
        assert any(d.issue_type == IssueType.QUANTITY_MISMATCH for d in discrepancies)
        # 2 excess units * 65000 * 1.18 = 153400.0
        assert overcharge == 153400.00

    def test_partial_quantity_delivery_approved(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-PARTIAL",
            po_number="PO-2026-01",
            vendor_name="InfraTech Cloud Solutions Pvt Ltd",
            vendor_gstin="29AABCU9603R1ZM",
            invoice_date="2026-02-01",
            line_items=[
                LineItem(
                    item_description="Dell Latitude 5440 Enterprise Laptop",
                    hsn_code="84713010",
                    quantity=5,  # Partial delivery <= 10
                    unit_price=65000.0,
                    gst_rate=18.0,
                    taxable_amount=325000.0,
                    cgst_amount=29250.0,
                    sgst_amount=29250.0,
                    total_amount=383500.0,
                )
            ],
            subtotal=325000.0,
            total_tax=58500.0,
            grand_total=383500.0,
        )
        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.APPROVED
        assert len(discrepancies) == 0
        assert overcharge == 0.0

    def test_nonexistent_po_flagged(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-NOPO",
            po_number="PO-9999-99",
            vendor_name="Unknown Vendor",
            invoice_date="2026-02-01",
            line_items=[],
            grand_total=5000.0,
        )
        verdict, discrepancies, _ = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.FLAGGED
        assert discrepancies[0].issue_type == IssueType.PO_NOT_FOUND

    def test_empty_line_items_never_approved(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-EMPTY",
            po_number="PO-2026-01",
            vendor_name="InfraTech Cloud Solutions Pvt Ltd",
            vendor_gstin="29AABCU9603R1ZM",
            invoice_date="2026-02-01",
            line_items=[],
            grand_total=0.0,
        )
        verdict, discrepancies, _ = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.FLAGGED
        assert any(d.issue_type == IssueType.MATH_ERROR for d in discrepancies)

    def test_line_total_and_grand_total_math_error_flagged(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-MATH",
            po_number="PO-2026-01",
            vendor_name="InfraTech Cloud Solutions Pvt Ltd",
            vendor_gstin="29AABCU9603R1ZM",
            invoice_date="2026-02-01",
            line_items=[
                LineItem(
                    item_description="Dell Latitude 5440 Enterprise Laptop",
                    hsn_code="84713010",
                    quantity=10,
                    unit_price=65000.0,
                    gst_rate=18.0,
                    taxable_amount=650000.0,
                    cgst_amount=58500.0,
                    sgst_amount=58500.0,
                    total_amount=770000.0,  # Inflated line total (should be 767000)
                )
            ],
            subtotal=650000.0,
            total_tax=117000.0,
            grand_total=770000.0,  # Inflated grand total
        )
        verdict, discrepancies, overcharge = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.FLAGGED
        math_issues = [d for d in discrepancies if d.issue_type == IssueType.MATH_ERROR]
        assert len(math_issues) == 2
        assert overcharge == 6000.00  # 3000 on line total + 3000 on grand total

    def test_vendor_gstin_mismatch_flagged(self, fresh_db: Path):
        inv = ExtractedInvoice(
            invoice_number="INV-TEST-GSTIN",
            po_number="PO-2026-01",
            vendor_name="InfraTech Cloud Solutions Pvt Ltd",
            vendor_gstin="27ZZZZZ9999Z1Z9",
            invoice_date="2026-02-01",
            line_items=[
                LineItem(
                    item_description="Dell Latitude 5440 Enterprise Laptop",
                    hsn_code="84713010",
                    quantity=10,
                    unit_price=65000.0,
                    gst_rate=18.0,
                    taxable_amount=650000.0,
                    cgst_amount=58500.0,
                    sgst_amount=58500.0,
                    total_amount=767000.0,
                )
            ],
            subtotal=650000.0,
            total_tax=117000.0,
            grand_total=767000.0,
        )
        verdict, discrepancies, _ = audit_invoice(inv, db_path=fresh_db)
        assert verdict == ReconciliationVerdict.FLAGGED
        assert any(d.issue_type == IssueType.VENDOR_MISMATCH for d in discrepancies)

    def test_mime_detection_and_offline_image_error(self, monkeypatch):
        assert detect_mime_type(b"%PDF-1.4...") == "application/pdf"
        assert detect_mime_type(b"\x89PNG\r\n\x1a\n...") == "image/png"
        assert detect_mime_type(b"\xff\xd8\xff\xe0...") == "image/jpeg"

        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        with pytest.raises(ValueError, match="requires GEMINI_API_KEY"):
            extract_invoice(b"\x89PNG\r\n\x1a\nfake_png")


class TestFastAPIEndpoints:
    """Integration tests for FastAPI routes using an isolated DB."""

    def test_api_end_to_end_with_isolated_db(self, tmp_path: Path, monkeypatch):
        import src.api as api_mod
        import src.auditor as auditor_mod

        test_db = tmp_path / "api_erp.db"
        reset_erp_database(test_db)
        monkeypatch.setattr(api_mod, "DEFAULT_DB_PATH", test_db)
        monkeypatch.setattr(auditor_mod, "DEFAULT_DB_PATH", test_db)
        monkeypatch.setattr("src.graph.DEFAULT_DB_PATH", test_db)

        client = TestClient(api_mod.app)

        assert client.get("/health").status_code == 200
        assert len(client.get("/purchase-orders").json()) == 6
        assert len(client.get("/sample-invoices").json()) == 6
        assert len(client.get("/erp/tables").json()["processed_invoices"]) == 1

        # Sample preview mode repeated twice stays APPROVED
        with open(SAMPLE_DIR / "INV-1001_clean.pdf", "rb") as f:
            pdf_bytes = f.read()

        for _ in range(2):
            res = client.post(
                "/reconcile",
                files={"file": ("INV-1001_clean.pdf", pdf_bytes, "application/pdf")},
                data={"commit_to_erp": "false"},
            )
            assert res.status_code == 200
            assert res.json()["verdict"] == "APPROVED"

        # Custom commit mode approves first, flags duplicate on second, and reset clears it
        res1 = client.post(
            "/reconcile",
            files={"file": ("INV-1001_clean.pdf", pdf_bytes, "application/pdf")},
            data={"commit_to_erp": "true"},
        )
        assert res1.status_code == 200
        assert res1.json()["verdict"] == "APPROVED"

        res2 = client.post(
            "/reconcile",
            files={"file": ("INV-1001_clean.pdf", pdf_bytes, "application/pdf")},
            data={"commit_to_erp": "true"},
        )
        assert res2.status_code == 200
        assert res2.json()["verdict"] == "FLAGGED"
        assert res2.json()["is_duplicate"] is True

        reset_res = client.post("/erp/reset")
        assert reset_res.status_code == 200
        assert len(client.get("/erp/tables").json()["processed_invoices"]) == 1

        # Offline PNG upload returns clean HTTP 400
        monkeypatch.delenv("GEMINI_API_KEY", raising=False)
        img_res = client.post(
            "/reconcile",
            files={"file": ("scan.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
        )
        assert img_res.status_code == 400
        assert "GEMINI_API_KEY" in img_res.json()["detail"]
