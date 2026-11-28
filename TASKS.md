# TASKS.md — LedgerGuard Development Checklist

## Milestone 1: Environment Setup, Database & Data Seeding
- [ ] **Task 1.1: Project Scaffolding & Dependencies**
  - Create `pyproject.toml` / `requirements.txt` with lightweight, pinned dependencies (`fastapi`, `uvicorn`, `langgraph`, `pydantic`, `google-genai`, `pypdf`, `reportlab`, `pytest`, `python-dotenv`).
  - Create `.env.example` defining `GEMINI_API_KEY` (optional for local fallback).
  - Create directory layout (`src/`, `scripts/`, `data/`, `sample_invoices/`, `frontend/`, `tests/`).
- [ ] **Task 1.2: Pydantic v2 Schemas (`src/schemas.py`)**
  - Define `LineItem`, `ExtractedInvoice`, `AuditFinding`, and `ReconciliationReport`.
  - Add validator logic for currency rounding and positive quantity constraints.
- [ ] **Task 1.3: SQLite ERP Schema & Seeding Script (`scripts/seed_data.py`)**
  - Implement SQLite initialization for `purchase_orders`, `po_line_items`, and `processed_invoices`.
  - Seed 3 real-world POs (IT Hardware, Office Supplies, Industrial Consumables).
  - Implement PDF generation using `reportlab` to produce 6 sample PDF invoices (3 clean, 3 tampered with exact drift, tax, and phantom errors).
  - Validate database contents and verify generated PDFs.

---

## Milestone 2: Extractor, Deterministic Auditor & LangGraph Pipeline
- [ ] **Task 2.1: Dual Multimodal Extractor (`src/extractor.py`)**
  - Implement primary Google Gemini Free API (`google-genai` with `gemini-2.5-flash`) with structured `response_schema`.
  - Implement deterministic offline fallback using `pypdf` + regex pattern matching.
  - Write test harness verifying fallback extraction parity with clean invoice data.
- [ ] **Task 2.2: Deterministic Financial Auditor (`src/auditor.py`)**
  - Implement PO lookup and status check.
  - Implement duplicate invoice detection.
  - Implement line-item fuzzy matching (by description + HSN code).
  - Implement quantity tolerance & remaining limit verification.
  - Implement contracted unit-price check with drift calculation.
  - Implement Indian GST slab validation (0%, 5%, 12%, 18%, 28%) and exact formula math check.
  - Implement grand total validation.
- [ ] **Task 2.3: LangGraph Reconciliation State Machine (`src/graph.py`)**
  - Define `ReconciliationState` TypedDict.
  - Build nodes: `extract_node`, `reconcile_node`, `auto_approve_node`, `draft_dispute_node`.
  - Build conditional router `route_decision` based on audit findings count.
  - Compile `StateGraph` and test with mock inputs.

---

## Milestone 3: FastAPI Backend & React + Vite + Tailwind CSS Frontend
- [ ] **Task 3.1: FastAPI REST Service (`src/api.py`)**
  - Implement `GET /health` with system diagnostics and active parser mode.
  - Implement `GET /purchase-orders` to list available ERP records.
  - Implement `GET /sample-invoices` to provide pre-seeded test invoice filenames and metadata.
  - Implement `POST /reconcile` accepting PDF/image uploads, executing the LangGraph workflow, and returning `ReconciliationReport`.
  - Add CORS middleware for local Vite dev server and mount `frontend/dist` for static single-server deployment.
- [ ] **Task 3.2: Modern React + Vite + Tailwind Frontend (`frontend/`)**
  - Initialize Vite + React + Tailwind CSS project with minimal, fast dependencies (Lucide icons, standard fetch API).
  - Build top navigation bar with system status, LLM mode indicator, and active PO counter.
  - Build invoice selection area: Drag-and-drop file uploader + quick-load buttons for the 6 seeded sample invoices.
  - Build two-column layout: Side-by-side invoice preview (PDF embedded viewer) and reconciliation results pane.
  - Build visual status banner: High-contrast `APPROVED` (emerald) vs `FLAGGED` (rose) badge with overall discrepancy summary.
  - Build line-item audit table: Expected PO values vs billed values, highlighting deltas in red.
  - Build telemetry bar: Latency (ms), parser model used, and calculated token/compute cost ($0.00).
  - Build vendor dispute generator modal/drawer: Pre-drafted formal dispute letter with one-click clipboard copy.
  - Verify clean production build (`npm run build`).

---

## Milestone 4: Verification, Dockerization & Deployment
- [ ] **Task 4.1: Comprehensive Unit & Integration Tests (`tests/`)**
  - Test all 6 sample PDFs against the auditor pipeline.
  - Verify zero false positives on clean invoices (`INV-2024-001`, `002`, `003`).
  - Verify 100% detection on tampered invoices (`INV-2024-004`, `005`, `006`).
- [ ] **Task 4.2: Hugging Face Spaces Multi-Stage Deployment Configuration**
  - Write multi-stage `Dockerfile`:
    - Stage 1: Node 20-alpine (`npm run build` in `frontend/`).
    - Stage 2: Python 3.11-slim (copies `frontend/dist` and runs FastAPI on port 7860 as non-root user).
  - Create `README.md` containing architectural diagrams, interview highlights, and setup commands.
  - Verify memory consumption remains under 1.5 GB on CPU execution.
