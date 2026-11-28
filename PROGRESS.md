# PROGRESS.md — LedgerGuard Execution Status & Session Log

## 1. Project Overview & Health
- **Status:** Architecture updated to decoupled React + Vite + Tailwind CSS frontend; Initialized governance files,awaiting user review before Milestone 1 implementation.
- **Active Phase:** Pre-Implementation Governance & Memory Setup
- **Architecture Health:** 🟢 Ready for Milestone 1

---

## 2. Environment Setup Commands
To set up the development environment locally:

```bash
# 1. Backend: Create and activate virtual environment (Python 3.11+)
python -m venv venv
.\venv\Scripts\Activate.ps1    # On Windows PowerShell
# source venv/bin/activate     # On Linux / macOS

# 2. Backend: Install Python dependencies
pip install -r requirements.txt

# 3. Frontend: Install Node dependencies & run dev server
cd frontend
npm install
npm run dev                    # Runs on http://localhost:5173
cd ..

# 4. Configure environment variables (optional for local fallback)
copy .env.example .env
# Set GEMINI_API_KEY in .env

# 5. Initialize SQLite ERP database & generate 6 sample PDF invoices
python scripts/seed_data.py

# 6. Run FastAPI backend server (CORS-enabled for Vite, or serving frontend/dist)
uvicorn src.api:app --reload --port 8000
```

---

## 3. Session Log

### Session 1: Governance & Memory Setup
- **Completed Work:**
  - Created initial governance files: `AGENTS.md`, `SPEC.md`, `TASKS.md`, `DECISIONS.md`, and `PROGRESS.md`.

### Session 2: UI Architecture Upgrade (React + Vite + Tailwind CSS)
- **Completed Work:**
  - Replaced Streamlit UI references with a modern decoupled **React + Vite + Tailwind CSS** SPA in `frontend/`.
  - Updated `AGENTS.md`: Reflected FastAPI + React stack, multi-stage Dockerfile, and lightweight component rules.
  - Updated `SPEC.md`: Enhanced Section 2.7 to detail FastAPI REST API + React SPA architecture, interactive side-by-side invoice preview, and production static build serving.
  - Updated `TASKS.md`: Restructured Milestone 3 with dedicated FastAPI CORS/static tasks and modern React frontend components (verdict badge, discrepancy table, telemetry, dispute letter drawer).
  - Updated `DECISIONS.md`: Added **Decision 3: Decoupled React + Vite + Tailwind CSS Frontend over Streamlit**, documenting technical justification, portfolio polish, and operational trade-offs.
  - Updated `PROGRESS.md`: Added dual backend/frontend setup instructions and updated session state.
- **Identified Risks & Mitigations:**
  - *Risk:* Dual development servers (FastAPI port 8000 + Vite port 5173) causing CORS issues during local development.
    - *Mitigation:* Explicitly configure `CORSMiddleware` in `src/api.py` allowing `localhost:5173`.
  - *Risk:* Gemini API free tier rate limits or absent user API key.
    - *Mitigation:* Deterministic `pypdf` + regex fallback extractor in `src/extractor.py`.
  - *Risk:* High frontend asset weight on slow connections,Floating-point rounding discrepancies in GST calculations..
    - *Mitigation:* Pure Tailwind utility styling with zero heavy 3D/physics dependencies; production build bundled cleanly under 300 KB,Deterministic `pypdf` + regex fallback extractor in `src/extractor.py.
- **Next Step:**
  - Await user approval of updated governance files, then proceed with **Milestone 1** (Task 1.1: Project scaffolding & dependencies, Task 1.2: Pydantic v2 schemas, Task 1.3: SQLite database & seed script with `reportlab` PDF generation).
