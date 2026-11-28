# SPEC.md — LedgerGuard System Specification

## 1. Problem Statement
Accounts and procurement teams in modern enterprises lose substantial capital and hundreds of man-hours each month manually cross-referencing incoming vendor PDF and scanned invoices against ERP Purchase Orders (POs). Manual reconciliation suffers from critical failure modes:
1. **Unit-Price Drift:** Vendors bill slightly higher unit rates than contracted in the PO.
2. **Phantom Line Items:** Invoicing items not present in the original PO.
3. **Quantity Overages:** Invoicing quantities exceeding remaining PO delivery quantities.
4. **GST / Tax Slab Errors:** Application of incorrect Indian GST slabs (e.g., charging 18% instead of statutory 12%) or tax calculation rounding errors.
5. **Duplicate Invoicing:** Submitting identical invoice IDs across multiple fiscal cycles.

**LedgerGuard** automates this verification pipeline autonomously, combining multimodal LLM extraction with strict deterministic mathematical audit engines.

---

## 2. System Architecture & Component Design

```
                     +----------------------------+
                     | Incoming Invoice (PDF/Img) |
                     +--------------+-------------+
                                    |
                                    v
                     +----------------------------+
                     |      src/extractor.py      |
                     |  [Gemini 2.5 Flash /       |
                     |   Deterministic Fallback]  |
                     +--------------+-------------+
                                    | ExtractedInvoice (Pydantic v2)
                                    v
+-------------------+       +---------------------+
|   data/erp.db     |<----->|   src/auditor.py    |
| (SQLite Mock ERP) |       | (Pure Python Math & |
+-------------------+       |  Tolerance Checker) |
                            +----------+----------+
                                       |
                                       v
                            +---------------------+
                            |    src/graph.py     |
                            | (LangGraph Engine)  |
                            +----+-----------+----+
                                 |           |
                     [No Errors] |           | [Discrepancies Found]
                                 v           v
                        +--------------+   +-------------------+
                        | Auto-Approve |   |   Draft Dispute   |
                        | (Record ERP) |   |  (Vendor Email)   |
                        +--------------+   +-------------------+
                                       \   /
                                        v v
                        +--------------------------------+
                        |      FastAPI (src/api.py)      |
                        +---------------+----------------+
                                        | REST API (JSON / Multipart)
                                        v
                        +--------------------------------+
                        |  React + Vite + Tailwind UI    |
                        |          (frontend/)           |
                        +--------------------------------+
```

### 2.1 Storage Layer: `data/erp.db` (SQLite)
A local, serverless relational database simulating the enterprise ERP with three normalized tables:
- `purchase_orders`:
  - `po_number` (TEXT PRIMARY KEY)
  - `vendor_name` (TEXT)
  - `vendor_gstin` (TEXT)
  - `issue_date` (TEXT)
  - `status` (TEXT: 'OPEN', 'PARTIALLY_FULFILLED', 'CLOSED')
  - `total_amount` (REAL)
- `po_line_items`:
  - `id` (INTEGER PRIMARY KEY AUTOINCREMENT)
  - `po_number` (TEXT, FOREIGN KEY)
  - `item_description` (TEXT)
  - `hsn_code` (TEXT)
  - `quantity` (INTEGER)
  - `unit_price` (REAL)
  - `gst_rate` (REAL: 0.0, 5.0, 12.0, 18.0, 28.0)
  - `taxable_amount` (REAL)
- `processed_invoices`:
  - `invoice_number` (TEXT PRIMARY KEY)
  - `po_number` (TEXT)
  - `vendor_gstin` (TEXT)
  - `invoice_date` (TEXT)
  - `total_amount` (REAL)
  - `reconciliation_status` (TEXT: 'APPROVED', 'FLAGGED', 'REJECTED')
  - `findings_json` (TEXT)
  - `processed_at` (TEXT)

### 2.2 Synthetic Data & Ground Truth: `sample_invoices/`
Generated deterministically via `scripts/seed_data.py` using Python's `reportlab` library:
- **Clean Invoices (Expected: APPROVED):**
  1. `INV-2024-001.pdf` -> Matches `PO-9001` (Hardware IT Supplies, 18% GST).
  2. `INV-2024-002.pdf` -> Matches `PO-9002` (Office Furniture, 12% GST).
  3. `INV-2024-003.pdf` -> Matches `PO-9003` (Stationery & Consumables, 5% GST).
- **Tampered Invoices (Expected: FLAGGED):**
  4. `INV-2024-004-PRICE-DRIFT.pdf` -> Unit price altered from ₹1,200 to ₹1,450 for line item 2.
  5. `INV-2024-005-GST-ERROR.pdf` -> Wrong GST slab applied (charged 18% instead of contracted 12% + math distortion).
  6. `INV-2024-006-PHANTOM-ITEM.pdf` -> Extra unapproved line item ("Unscheduled Express Handling Fee") added + duplicate invoice test.

### 2.3 Schemas: `src/schemas.py`
Pydantic v2 data models enforcing strict field constraints:
- `LineItem`: `item_description`, `hsn_code`, `quantity`, `unit_price`, `gst_rate`, `taxable_amount`, `cgst_amount`, `sgst_amount`, `igst_amount`, `total_amount`.
- `ExtractedInvoice`: `invoice_number`, `po_number`, `vendor_name`, `vendor_gstin`, `invoice_date`, `line_items`, `subtotal`, `total_tax`, `grand_total`.
- `AuditFinding`: `severity` ('CRITICAL', 'WARNING', 'INFO'), `issue_type` ('PRICE_MISMATCH', 'GST_SLAB_MISMATCH', 'PHANTOM_ITEM', 'DUPLICATE_INVOICE', 'MATH_ERROR', 'PO_NOT_FOUND'), `item_ref`, `expected`, `actual`, `message`.
- `ReconciliationReport`: `invoice_number`, `po_number`, `verdict` ('APPROVED' | 'FLAGGED'), `confidence_score`, `findings`, `total_discrepancy_amount`, `dispute_draft`.

### 2.4 Multimodal Extractor: `src/extractor.py`
- Primary: Multimodal extraction using Google Gemini Free API (`google-genai` SDK with `gemini-2.5-flash`) sending invoice PDF/image buffers with a strict Pydantic JSON schema (`response_schema=ExtractedInvoice`).
- Local Fallback: Deterministic text extraction via `pypdf` coupled with regex parsers for PO number, Invoice ID, GSTINs, and tabular regex parsers for line items. Activates when `GEMINI_API_KEY` is unset or quota is exceeded.

### 2.5 Deterministic Auditor: `src/auditor.py`
Pure Python verification rules with zero LLM calculations:
- Check 1: Existence of `po_number` in `data/erp.db`.
- Check 2: Deduplication against `processed_invoices` table.
- Check 3: Line item 1:1 mapping against PO items (using normalized string match and HSN code).
- Check 4: Quantity tolerance check (`actual_qty <= po_remaining_qty`).
- Check 5: Unit price variance check (`abs(actual_unit_price - po_unit_price) < 0.01`).
- Check 6: Statutory Indian GST slab check (rate must match PO slab: 0, 5, 12, 18, 28) and tax formula audit (`taxable_amount * (gst_rate / 100) == total_tax`).
- Check 7: Grand total recalculation (`sum(line_item_totals) == grand_total`).

### 2.6 State Machine: `src/graph.py` (LangGraph)
A robust `StateGraph` with workflow state `ReconciliationState`:
1. `extract_node`: Runs Gemini / fallback extraction.
2. `reconcile_node`: Runs deterministic audit engine against SQLite.
3. `route_decision` (Conditional Edge):
   - If findings count == 0: route to `auto_approve_node`.
   - If findings count > 0: route to `draft_dispute_node`.
4. `auto_approve_node`: Commits invoice to `processed_invoices` in `data/erp.db` with status 'APPROVED'.
5. `draft_dispute_node`: Generates a professional, itemized vendor dispute notification detailing discrepancies and payment holds.

### 2.7 API & UI Layers: `src/api.py` & `frontend/` (React + Vite + Tailwind CSS)
- **FastAPI Backend (`src/api.py`):**
  - `POST /reconcile`: Accepts file upload (multipart form data), executes LangGraph workflow, returns `ReconciliationReport`.
  - `GET /purchase-orders`: Lists active POs from `erp.db`.
  - `GET /health`: System diagnostics, engine status, and LLM mode (Gemini vs Offline Fallback).
  - Static File Serving: Mounts production build directory (`frontend/dist`) for standalone single-container serving in Docker and Hugging Face Spaces.
- **Frontend SPA (`frontend/`):**
  - Framework: React 18+ with Vite for ultra-fast HMR and lightweight bundle sizes.
  - Styling: Tailwind CSS for clean, professional enterprise financial audit design.
  - Features:
    - Side-by-side view: Interactive document previewer alongside audit results.
    - Sample invoice selector: One-click testing with pre-seeded clean and tampered invoices.
    - Verdict banner: Instant visual status (emerald-600 APPROVED badge vs rose-600 FLAGGED badge).
    - Line-item discrepancy table: Tabular delta view highlighting expected PO values vs billed invoice values.
    - Real-time telemetry: Latency (ms), active parser indicator, and API cost calculation.
    - Vendor dispute generator: Formatted dispute email with one-click copy and hold notices.

---

## 3. Acceptance Criteria
1. Running `python scripts/seed_data.py` builds `data/erp.db` and generates 6 realistic PDF invoices (3 clean, 3 tampered).
2. The React frontend builds cleanly (`npm run build`) into `frontend/dist` with zero lint/build errors and minimal asset weight (<300 KB gzipped).
3. Processing `INV-2024-004-PRICE-DRIFT.pdf` via UI or API flags exact unit-price inflation and line variance in <5 seconds.
4. Processing `INV-2024-005-GST-ERROR.pdf` flags statutory tax slab discrepancy and math inaccuracy in <5 seconds.
5. Processing `INV-2024-006-PHANTOM-ITEM.pdf` flags unapproved extra item and duplicate submission in <5 seconds.
6. All calculations are 100% deterministic with zero floating point or LLM math errors.
7. The entire unified application boots smoothly in Docker / Hugging Face Spaces (CPU tier, <2GB RAM usage).
