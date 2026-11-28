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
