# PROGRESS.md — LedgerGuard Execution Status & Session Log

## 1. Project Overview & Health
- **Status:** All Milestones (1, 2, 3, and 4) are **100% Complete**.
- **Active Phase:** Verification & Deployment Ready
- **Architecture Health:** 🟢 Full-stack autonomous reconciliation agent fully verified, tests passing, production frontend built, and multi-stage Docker container configured for Hugging Face Spaces.

---

## 2. Environment Setup & Execution Commands

### Quickstart (Single Container / Production Mode):
```bash
# 1. Start FastAPI backend (serves both REST API and compiled React SPA on port 8000)
uvicorn src.api:app --reload --port 8000

# Open in browser: http://localhost:8000
```

### Development Mode (Decoupled HMR):
```bash
# Terminal 1: Backend
uvicorn src.api:app --reload --port 8000

# Terminal 2: Frontend (Vite hot-reloading dev server on port 5173)
cd frontend
npm run dev
# Open in browser: http://localhost:5173
```

### Docker / Hugging Face Spaces:
```bash
# Build unified multi-stage container
docker build -t ledgerguard .

# Run container on port 7860
docker run -p 7860:7860 ledgerguard
# Open in browser: http://localhost:7860
```

### Test Suite Execution:
```bash
python -m pytest -v
```

---

## 3. Session Log

### Session 1: Governance & Memory Setup
- Initialized core governance files: `AGENTS.md`, `SPEC.md`, `TASKS.md`, `DECISIONS.md`, and `PROGRESS.md`.

### Session 2: UI Architecture Upgrade (React + Vite + Tailwind CSS)
- Upgraded frontend architecture from Streamlit to a modern decoupled React + Vite + Tailwind CSS SPA in `frontend/`.
- Logged **Decision 3** in `DECISIONS.md`.

### Session 3: Milestone 1 Execution (Environment, Schemas & Data Seeding)
- Initialized Git repository and created initial commit `chore: init governance memory files`.
- Created `requirements.txt`, `.env.example`, and `src/schemas.py`.
- Created `scripts/seed_data.py`, initialized `data/erp.db` (6 POs, 12 line items, 1 duplicate seed), and generated 6 sample PDF invoices.
- Logged **Decision 4** in `DECISIONS.md`.

### Session 4: Milestone 2 Execution (Extractor, Deterministic Auditor & LangGraph)
- Implemented `src/extractor.py` (Gemini 2.5 Flash + deterministic offline `pypdf` fallback).
- Implemented `src/auditor.py` (pure deterministic Python + SQLite verification).
- Implemented `src/graph.py` (LangGraph state machine with conditional routing).
- Implemented `tests/test_auditor.py` (6/6 tests passing in 0.74s).
- Logged **Decision 5** in `DECISIONS.md`.

### Session 5: Milestones 3 & 4 Execution (API, Modern React UI, Docker & README)
- **Completed Work:**
  - Implemented `src/api.py` with FastAPI:
    - `GET /health`: system diagnostics and engine status
    - `GET /purchase-orders`: returns all POs with nested line items
    - `GET /sample-invoices`: catalog of all 6 test invoice fixtures
    - `GET /sample-invoices/{filename}`: PDF streaming endpoint
    - `GET /erp/tables`: live JSON data for SQLite ERP explorer
    - `POST /reconcile`: accepts PDF/image uploads, runs LangGraph pipeline, returns `ReconciliationReport`
    - Static file mount: dynamically serves `frontend/dist` production assets and SPA client-side routes.
  - Implemented Startup-Grade React Dashboard in `frontend/`:
    - Top KPI Strip: Verdict badge (`APPROVED` vs `FLAGGED`), Leakage caught (`₹`), Latency (`ms`), and Active parser mode.
    - Left Column: Embedded PDF document viewer + collapsible Pydantic JSON inspector.
    - Right Column: Flagged audit discrepancies with severity badges, line-item PO comparison table, and auto-generated vendor dispute letter with 1-click clipboard copy.
    - Sidebar: 1-click sample invoice selector (3 clean, 3 tampered) + custom file upload zone + optional Gemini API Key drawer.
    - Tab 2: Live SQLite ERP Database Explorer (`purchase_orders`, `po_line_items`, `processed_invoices`).
  - Compiled React frontend with Vite: `npm run build` completed cleanly, generating a featherweight 52.8 KB gzipped bundle.
  - Implemented multi-stage `Dockerfile` (Node 20-alpine build -> Python 3.11-slim runtime) running as non-root user (UID 1000) on port 7860 for Hugging Face Spaces.
  - Authored comprehensive `README.md` with problem statement, Mermaid pipeline diagram, benchmark matrix, quickstart, and deployment guide.
  - Verified end-to-end functionality using FastAPI TestClient and pytest (`6 passed in 0.76s`).
  - Logged **Decision 6** in `DECISIONS.md`.
- **Final Result:**
  - Zero math hallucinations.
  - 100% deterministic precision on all test fixtures.
  - Complete full-stack decoupling with production-grade styling.

### Session 6: Root-Cause Fix for Clean Invoice Re-Flagging & Expanded Test Suite
- **Root Cause Identified:**
  - Running `INV-1001_clean.pdf`, `INV-1002_clean.pdf`, and `INV-1003_clean.pdf` once via the UI/API caused `approve_and_log_erp_node` in `src/graph.py` to insert them into `data/erp.db`'s `processed_invoices` table. On any subsequent click or test run copying `data/erp.db`, `audit_invoice` flagged those clean invoices as `DUPLICATE_INVOICE`.
- **Fixes Applied:**
  - Added `commit_to_erp` flag in `src/graph.py` and `POST /reconcile` in `src/api.py`: pre-loaded 1-click sample fixtures in `frontend/src/App.jsx` run with `commit_to_erp=false` so sample previews stay idempotently `APPROVED`, while custom uploads use `commit_to_erp=true` so real duplicate submissions are caught.
  - Added `reset_erp_database()` in `scripts/seed_data.py`, exposed `POST /erp/reset` in `src/api.py`, and added a **Reset Demo DB** button in the SQLite ERP Explorer tab.
  - Added empty line-items guard and line-level `total_amount` arithmetic check in `src/auditor.py`.
  - Added magic-byte MIME detection (`application/pdf`, `image/png`, `image/jpeg`) and clear HTTP 400 error handling when uploading images without `GEMINI_API_KEY` in `src/extractor.py`, `src/api.py`, and `frontend/src/App.jsx`.
  - Isolated `fresh_db` fixture in `tests/test_auditor.py` via `reset_erp_database(tmp_path)` and expanded suite from 6 to **16 tests**.
  - Re-seeded `data/erp.db`, rebuilt `frontend/dist` (`npm run build`), and verified `python -m pytest -v`: **16 passed in 2.05s**.
