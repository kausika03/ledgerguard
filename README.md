# 🛡️ LedgerGuard — Autonomous Invoice, GST & ERP PO Reconciliation Agent

[![Live Demo](https://img.shields.io/badge/🚀_Live_Demo-Render-46E3B7?style=for-the-badge&logo=render&logoColor=000)](https://ledgerguard-g636.onrender.com/)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React 18 + Vite](https://img.shields.io/badge/React_18_+_Vite-61DAFB?style=for-the-badge&logo=react&logoColor=000)](https://vitejs.dev/)
[![LangGraph](https://img.shields.io/badge/LangGraph-Orchestration-FF6B00?style=for-the-badge)](https://github.com/langchain-ai/langgraph)
[![Tests Passing](https://img.shields.io/badge/Pytest-16%2F16_Passed-22C55E?style=for-the-badge)](tests/test_auditor.py)

> **Live Interactive Demo:** **[https://ledgerguard-g636.onrender.com/](https://ledgerguard-g636.onrender.com/)** *(free tier may take ~45s to wake if idle)*  
> Autonomous multimodal financial auditor that cross-verifies B2B vendor invoices against SQLite ERP Purchase Orders—catching unit-price drift, statutory GST slab violations, phantom line items, and duplicate billing with **100% deterministic Python math** and **zero LLM arithmetic hallucinations**.

---

## 📌 Problem Statement & Business Impact

Enterprise Accounts Payable (AP) and procurement teams lose **2%–4% of annual procurement spend** and hundreds of manual audit hours cross-checking vendor PDFs and scanned invoices against ERP Purchase Orders (POs). Manual review routinely misses:

1. **Unit-Price Drift:** Vendors silently billing above contracted PO unit rates (e.g., `+₹450/unit` inflation).
2. **Statutory GST Slab Violations:** Charging `18%` GST on items contracted under `12%` or `5%` Indian GST slabs, causing tax leakage and compliance risk.
3. **Phantom Line Items:** Unapproved surcharges or handling fees appended to valid POs.
4. **Duplicate Invoicing:** Resubmitting previously settled invoice IDs across fiscal cycles.
5. **The "LLM Math" Trap:** Delegating financial arithmetic to probabilistic LLMs causes floating-point hallucinations and non-auditable results.

**LedgerGuard** solves this by strictly separating **perception** (Gemini 2.5 Flash multimodal extraction with an offline `pypdf` + regex fallback) from **verification** (pure deterministic Python arithmetic + SQLite ERP cross-checks orchestrated by LangGraph).

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    subgraph INTAKE["1. Document Ingestion"]
        A["Vendor Invoice (PDF / PNG / JPG)"]
    end

    subgraph EXTRACTOR["2. Dual-Engine Structured Extraction"]
        B{"GEMINI_API_KEY\nConfigured?"}
        C["Primary: Gemini 2.5 Flash\n(Structured Pydantic v2 Output)"]
        D["Offline Fallback: pypdf + Regex\n(Deterministic Tabular Parser)"]
        E["ExtractedInvoice (Pydantic v2)"]
    end

    subgraph AUDITOR["3. Deterministic Financial Auditor (Zero LLM Math)"]
        F[("data/erp.db\n(SQLite ERP)")]
        G["1. Duplicate Invoice Check"]
        H["2. PO Existence & Vendor GSTIN"]
        I["3. Line-Item HSN / Description Match"]
        J["4. Quantity & Unit-Price Drift"]
        K["5. Indian GST Slab & Math Audit"]
        L["6. Line & Grand Total Recalculation"]
    end

    subgraph LANGGRAPH["4. LangGraph State Machine"]
        M{"route_decision\n(Discrepancy Count)"}
        N["approve_and_log_erp\n(Commit APPROVED to SQLite)"]
        O["draft_dispute_email\n(Itemized Notice + Payment Hold)"]
    end

    subgraph PRESENTATION["5. API & Interactive UI"]
        P["FastAPI Backend (src/api.py)"]
        Q["React + Vite + Tailwind CSS Dashboard\n(PDF Preview, Deltas, Live ERP Explorer)"]
    end

    A --> B
    B -- Yes --> C --> E
    B -- No / Fallback --> D --> E
    E --> G & H & I & J & K & L
    F <--> G & H & I & J & K & L
    G & H & I & J & K & L --> M
    M -- "0 Findings" --> N --> P
    M -- "≥1 Findings" --> O --> P
    P <--> Q
```

---

## 🔐 Security & Privacy Architecture

- **Strict Schema Validation (Pydantic v2):** Every extracted invoice payload (`ExtractedInvoice`, `LineItem`) is validated with positive-quantity constraints, currency rounding (`round(v, 2)`), and strict type coercion before reaching the audit engine.
- **Zero Hardcoded Secrets:** API credentials (`GEMINI_API_KEY`) are never stored in source control. `.env` and local credential files are strictly excluded via `.gitignore`; `.env.example` contains placeholder keys only.
- **Environment-Isolated API Keys:** In production (Hugging Face Spaces), `GEMINI_API_KEY` is injected at runtime via encrypted Space Secrets or optional per-request UI input, with graceful offline fallback when absent.
- **Deterministic Audit Trails:** All monetary calculations, GST slab validations (`0%`, `5%`, `12%`, `18%`, `28%`), and discrepancy impact totals execute in pure Python (`src/auditor.py`) with zero LLM math, guaranteeing reproducible, auditable outputs.
- **Synthetic Demo Fixtures:** `data/erp.db` and `sample_invoices/*.pdf` are 100% programmatically generated synthetic B2B fixtures (`scripts/seed_data.py`) containing zero real customer or PII data.
- **Non-Root Containerization:** The production `Dockerfile` drops privileges to `appuser` (UID `1000`) and exposes only the FastAPI ASGI port (`7860`).

---

## 🧰 Tech Stack

| Layer | Technology | Role |
| :--- | :--- | :--- |
| **Multimodal Extraction** | `google-genai` (`gemini-2.5-flash`) + `pypdf` | Structured PDF/Image extraction + 100% offline deterministic fallback |
| **Validation & Schemas** | Pydantic v2 | Strict typed models (`ExtractedInvoice`, `AuditDiscrepancy`, `ReconciliationReport`) |
| **Agent Orchestration** | LangGraph (`StateGraph`) | Conditional routing between auto-approval and itemized vendor dispute drafting |
| **Deterministic Auditor** | Pure Python + SQLite | Zero-hallucination PO matching, GST slab audit, and duplicate detection |
| **Backend API** | FastAPI + Uvicorn | REST API + static SPA serving + CORS |
| **Frontend UI** | React 18 + Vite + Tailwind CSS + Lucide | Side-by-side PDF/Image preview, KPI strip, discrepancy cards, live ERP explorer |
| **Fixtures & Testing** | ReportLab + Pytest | Programmatic Indian B2B GST PDF generation & 16 automated tests |
| **Deployment** | Multi-stage Docker (`node:20-alpine` → `python:3.11-slim`) | Single-container deployment on Hugging Face Spaces (port `7860`) |

---

## 🧪 Verification & Benchmark Matrix

All 6 synthetic Indian B2B invoice fixtures in `sample_invoices/` plus edge-case and API integration scenarios are verified via `pytest`:

| Fixture | Contracted PO | Injected Anomaly | Expected Verdict | Caught Financial Impact |
| :--- | :--- | :--- | :---: | :---: |
| `INV-1001_clean.pdf` | `PO-2026-01` | None (IT Hardware, 18% GST) | `APPROVED` | `₹0.00` |
| `INV-1002_clean.pdf` | `PO-2026-02` | None (Office Furniture, 12% GST) | `APPROVED` | `₹0.00` |
| `INV-1003_clean.pdf` | `PO-2026-03` | None (Paper Supplies, 5% GST) | `APPROVED` | `₹0.00` |
| `INV-1004_price_hike.pdf` | `PO-2026-04` | `+₹450/unit` price drift on Cat6 cable | `FLAGGED` | `₹5,310.00` |
| `INV-1005_gst_mismatch.pdf` | `PO-2026-05` | `18%` GST billed instead of contracted `12%` | `FLAGGED` | `₹9,480.00` |
| `INV-1006_phantom_item.pdf` | `PO-2026-06` | Unapproved surcharge + duplicate invoice ID | `FLAGGED` | `₹159,300.00` (incl. duplicate exposure) |

Run the full test suite (16 unit, edge-case, and FastAPI integration tests):
```bash
python -m pytest -v
```

---

## 🚀 Local Setup & Docker Quickstart

### 1. Python + React Local Development
```bash
# Clone repository
git clone https://github.com/kausika03/ledgerguard.git
cd ledgerguard

# Backend setup
python -m venv venv
.\venv\Scripts\Activate.ps1    # Windows PowerShell
# source venv/bin/activate     # Linux / macOS
pip install -r requirements.txt

# Optional: configure Gemini API key (offline pypdf fallback works without a key)
copy .env.example .env

# Seed SQLite ERP database & 6 sample PDFs
python scripts/seed_data.py

# Build React frontend (or run `npm run dev` inside frontend/ for HMR)
cd frontend && npm install && npm run build && cd ..

# Start FastAPI server (serves API + compiled React UI)
uvicorn src.api:app --reload --port 8000
```
Open **`http://localhost:8000`** in your browser.

### 2. Docker (Single Container)
```bash
docker build -t ledgerguard .
docker run -p 7860:7860 -e GEMINI_API_KEY=your_key_optional ledgerguard
```
Open **`http://localhost:7860`**.

---

## 📡 API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/health` | Engine status, DB connectivity, and active extraction mode |
| `GET` | `/purchase-orders` | List all ERP purchase orders and contracted line items |
| `GET` | `/sample-invoices` | Catalog of the 6 pre-loaded clean & tampered PDF fixtures |
| `GET` | `/sample-invoices/{filename}` | Stream a sample invoice PDF |
| `GET` | `/erp/tables` | Inspect `purchase_orders`, `po_line_items`, and `processed_invoices` |
| `POST` | `/erp/reset` | Reset `data/erp.db` back to clean seeded state |
| `POST` | `/reconcile` | Upload PDF/PNG/JPG (`file`, optional `gemini_api_key`, `commit_to_erp`) → `ReconciliationReport` |
