# DECISIONS.md — Architecture & Technical Decision Records

## Decision 1: Hybrid LLM Extraction + Deterministic Python Math vs. End-to-End LLM Prompting
- **Context:**
  Large Language Models (LLMs) are exceptional at zero-shot visual document understanding, OCR interpretation, and handling diverse invoice layouts. However, LLMs are fundamentally probabilistic next-token predictors prone to hallucinations, precision loss in floating-point operations, and inconsistency when calculating tax rates or invoice totals.
- **Decision:**
  Adopt a hybrid architectural pattern:
  1. Multimodal LLM (`gemini-2.5-flash`) is constrained exclusively to schema extraction, mapping unstructured PDF/image invoices into a strongly typed Pydantic v2 `ExtractedInvoice` model.
  2. All reconciliation math (line item sum, GST slab calculation, unit price tolerance, grand total check) is performed by pure deterministic Python functions in `src/auditor.py`.
- **Trade-offs:**
  - *Pros:* 100% mathematical accuracy, zero arithmetic hallucinations, enterprise-grade auditability, reproducible error logging, and compliance with statutory financial auditing standards.
  - *Cons:* Requires maintaining explicit Pydantic schemas and deterministic comparison logic rather than relying on one-shot conversational prompts.

---

## Decision 2: SQLite Relational Database + LangGraph State Machine
- **Context:**
  Enterprise ERP reconciliation requires transactional record tracking, structured PO verification, and clear execution checkpoints (extract -> reconcile -> branch: approve vs. dispute). The solution must also run seamlessly on local laptops and free-tier cloud containers (Hugging Face Spaces CPU tier).
- **Decision:**
  Use embedded SQLite (`data/erp.db`) for the mock ERP store and LangGraph (`StateGraph`) for pipeline orchestration.
  1. **SQLite:** Zero server overhead, instant setup, file-based persistence, standard SQL compliance, and zero cloud cost.
  2. **LangGraph:** Provides a cyclically capable, type-safe state machine (`ReconciliationState`) with declarative conditional branching (`route_decision`), making workflow steps individually testable and observable.
- **Trade-offs:**
  - *Pros:* Instant boot, zero cloud infrastructure costs, deterministic workflow routing, seamless local development, and trivial containerization.
  - *Cons:* SQLite is single-writer (acceptable for prototype and single-tenant reconciliation demonstrations); LangGraph introduces a light framework dependency over raw Python functions, but provides structured state management and debugging hooks.

---

## Decision 3: Decoupled React + Vite + Tailwind CSS Frontend over Streamlit
- **Context:**
  While Streamlit offers fast one-file prototyping for data science scripts, it suffers from architectural limitations in production-facing portfolio projects: frequent full-page re-executions on user input, rigid CSS styling, difficult side-by-side synchronization for complex document auditing, and heavy WebSocket polling overhead. A professional enterprise reconciliation agent demands a slick, modern, responsive interface with precise layout control, instant feedback, and seamless copy-paste dispute handling.
- **Decision:**
  Replace Streamlit with a decoupled Single Page Application (SPA) in `frontend/` powered by **React 18+**, **Vite**, and **Tailwind CSS**, interfacing with the **FastAPI** backend via standard REST endpoints (`POST /reconcile`, `GET /purchase-orders`). For deployment, the Vite production build (`frontend/dist`) is served directly as static files by FastAPI or packaged via multi-stage Docker.
- **Trade-offs:**
  - *Pros:*
    - Polished, enterprise-grade look and feel with full visual hierarchy.
    - Zero unexpected script reruns or UI flicker; granular client-side state for dispute editing and side-by-side PDF previewing.
    - Minimal runtime overhead: compiled static JavaScript/HTML assets add virtually 0% CPU load and under 10MB memory usage compared to Streamlit's continuous Python runtime server.
    - Production-grade architecture demonstrating full-stack decoupling (FastAPI + React).
  - *Cons:*
    - Requires maintaining two separate development toolchains (Python venv + Node/npm) during local development instead of a single Python process.
    - Slightly higher initial scaffolding effort compared to writing a 50-line Streamlit script.

---

## Decision 4: Programmatic Synthetic Invoice Generation via ReportLab
- **Context:**
  Testing an autonomous financial reconciliation agent requires high-fidelity, varied PDF fixtures with controlled ground truth. Relying on static, manual mock files or copyrighted external documents makes automated testing brittle and prevents dynamic generation of edge cases (e.g., exact ₹450 price drift, specific GST slab distortions, or duplicate invoice numbers).
- **Decision:**
  Use Python's open-source `reportlab` library in `scripts/seed_data.py` to programmatically generate 6 standard Indian B2B tax invoice PDFs adhering to statutory GST layout standards (HSN codes, buyer/seller GSTINs, state codes, CGST/SGST/IGST breakdowns, bank NEFT details).
- **Trade-offs:**
  - *Pros:* 100% reproducible test environment, zero external asset hosting dependency, instant generation from a single CLI command, and precise mathematical control over test inputs and failure modes.
  - *Cons:* PDF layout design requires programmatic ReportLab table and flowable coordinate styling rather than visual template editing.

---

## Decision 5: LangGraph Conditional Router for Autonomous Approval vs. Itemized Vendor Dispute Drafting
- **Context:**
  In enterprise Accounts Payable (AP) operations, clean invoices that match contracted Purchase Orders must immediately be recorded into the ERP payment queue without manual friction. Conversely, non-compliant invoices (price drift, incorrect GST slabs, phantom items, duplicates) require an immediate, legally sound audit paper trail citing the exact PO clauses, line-item variances, and disputed INR amounts.
- **Decision:**
  Implement a deterministic LangGraph `StateGraph` with a conditional edge (`route_decision`):
  1. `audit_against_erp` inspects all deterministic findings from pure Python calculations.
  2. If 0 discrepancies are identified, the workflow branches to `approve_and_log_erp`, which commits the transaction into `data/erp.db` with status `APPROVED`.
  3. If $\ge 1$ discrepancy is identified, the workflow branches to `draft_dispute_email`, which programmatically generates a formal, itemized B2B dispute notice detailing expected vs. actual values and placing payment on hold.
- **Trade-offs:**
  - *Pros:* Clean operational separation between approval and dispute paths, zero LLM hallucinations in dispute notices, deterministic state transitions, and clear observability.
  - *Cons:* Requires managing state dictionaries and typing across nodes.

---

## Decision 6: Multi-Stage Containerization for Free Hugging Face Spaces (CPU Tier)
- **Context:**
  Deploying a decoupled full-stack architecture (React SPA + FastAPI + LangGraph + SQLite) on free cloud tiers like Hugging Face Spaces requires a single container that exposes port `7860`, uses minimal RAM (<1GB), boots in seconds, and runs as a non-root user (UID 1000).
- **Decision:**
  Use a multi-stage `Dockerfile`:
  1. **Stage 1 (Node 20-alpine):** Compiles the React + Vite + Tailwind CSS frontend into static production assets (`frontend/dist`), yielding an ultra-lightweight ~52 KB gzipped bundle.
  2. **Stage 2 (Python 3.11-slim):** Copies only the compiled static assets from Stage 1 into the Python runtime container, mounts them directly inside the FastAPI ASGI application at root `/`, seeds the SQLite database, and runs `uvicorn src.api:app --host 0.0.0.0 --port 7860` as non-root user `appuser` (UID 1000).
- **Trade-offs:**
  - *Pros:*
    - Zero Node.js runtime overhead in production; static assets are served efficiently by FastAPI.
    - Zero cloud infrastructure costs, 100% compliant with free Hugging Face Spaces CPU tier limits.
    - Eliminates multi-container orchestration (no docker-compose needed for deployment).
  - *Cons:* Docker build time requires two package install phases (npm + pip).
