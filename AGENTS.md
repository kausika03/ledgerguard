# AGENTS.md — LedgerGuard Agent Operating Guidelines & Rules

## 1. Project Mission & Identity
**LedgerGuard** is an Autonomous Invoice, GST & ERP Purchase-Order (PO) Reconciliation Agent designed to run 100% on free/open-source tools and deploy smoothly to free Hugging Face Spaces (CPU tier). It eliminates manual financial audits by cross-verifying multimodal vendor invoices against ERP records, catching unit-price drift, phantom line items, duplicate submissions, and GST slab calculation errors with zero mathematical hallucination.

---

## 2. Technology Stack & Environment
- **Core Runtime:** Python 3.11+
- **API Backend:** FastAPI (`uvicorn` ASGI server with CORS & static asset serving)
- **Workflow & State Orchestration:** LangGraph (StateGraph with conditional edge routing)
- **Data Validation & Schemas:** Pydantic v2
- **Database:** SQLite (`data/erp.db`) via standard library / lightweight ORM
- **Multimodal LLM:** Google Gemini Free API (`google-genai` SDK using `gemini-2.5-flash` with structured `response_schema` via `GEMINI_API_KEY`)
- **Offline Fallback Parser:** `pypdf` + regex heuristics for deterministic offline extraction
- **Synthetic Data & Fixtures:** `reportlab` for generating realistic compliant and tampered PDF invoices
- **Interactive Audit UI:** Modern React + Vite + Tailwind CSS frontend (`frontend/`) communicating with FastAPI, featuring side-by-side invoice preview, real-time telemetry, audit verdict badges, and vendor dispute generator
- **Containerization & Deployment:** Multi-stage Dockerfile (Node build -> Python 3.11-slim runtime) optimized for Hugging Face Spaces (CPU tier, <2GB RAM usage, non-root user)

---

## 3. Non-Negotiable Operational Rules

### Rule 1: Zero Paid SaaS & 100% Free / Open-Source
- Every dependency, library, model, and hosting strategy must be strictly free and open-source or free-tier without credit-card gating.
- Never introduce proprietary paid services (e.g., paid OCR APIs, proprietary vector DBs, paid ERP connectors).

### Rule 2: Strictly Deterministic Mathematics (Zero LLM Math)
- **NEVER** let an LLM compute additions, subtractions, multiplications, tax percentages, slab calculations, price tolerances, or currency conversions.
- The LLM's sole role in financial extraction is parsing unstructured text/multimodal documents into structured Pydantic models.
- All invoice calculations, line-item tally checks, GST rate validations (0%, 5%, 12%, 18%, 28%), and PO variance matching MUST be executed by pure, deterministic Python functions in `src/auditor.py`.

### Rule 3: Offline Graceful Degradation (Fallback Parser)
- The system must function deterministically even when `GEMINI_API_KEY` is absent, invalid, or rate-limited.
- If Gemini API fails or is unconfigured, fallback directly to the `pypdf` + regex extraction pipeline without crashing.

### Rule 4: Single-Task Granularity
- Work strictly one module/subtask at a time as outlined in `TASKS.md`.
- Do not jump ahead to UI or deployment before foundational schemas, data seeds, and core logic are tested and verified.

### Rule 5: Architecture Decision Logging (`DECISIONS.md`)
- After completing every architectural module or milestone, append a concise, interview-ready entry to `DECISIONS.md` explaining:
  1. **What** design/library was chosen
  2. **Why** it was chosen over alternatives
  3. **What trade-offs** were accepted

### Rule 6: Continuous Memory & State Sync (`TASKS.md` & `PROGRESS.md`)
- At the end of every session or completed milestone, update:
  - `TASKS.md`: Mark completed subtasks `[x]`.
  - `PROGRESS.md`: Record completed work, known bugs/risks, and explicit next steps.

### Rule 7: Lightweight Resource Footprint
- Target hardware: Standard laptop (16GB RAM) and free Hugging Face Spaces CPU tier (2 vCPU, 16GB memory max, minimal disk footprint).
- Avoid heavy runtime models (e.g., multi-gigabyte PyTorch/HuggingFace local weights) and heavy frontend bundle overheads (avoid heavy 3D/physics packages; stick to clean, performant React + Tailwind components),utilize lightweight libraries and remote free-tier APIs with local deterministic fallbacks..
