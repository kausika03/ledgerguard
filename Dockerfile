# Stage 1: Build modern React + Vite + Tailwind CSS frontend
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend

COPY frontend/package*.json ./
RUN npm ci

COPY frontend/ ./
RUN npm run build

# Stage 2: Python runtime for FastAPI + LangGraph agent
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=7860

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy backend source code and seed scripts
COPY src/ ./src/
COPY scripts/ ./scripts/
COPY pytest.ini .
COPY sample_invoices/ ./sample_invoices/

# Copy compiled frontend assets from Stage 1
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist

# Seed mock ERP database and sample PDF fixtures
RUN python scripts/seed_data.py

# Create non-root user for Hugging Face Spaces (UID 1000)
RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app
USER appuser

EXPOSE 7860

# Start FastAPI server using Render's dynamic $PORT (default 7860) serving API + static React SPA
CMD ["sh", "-c", "uvicorn src.api:app --host 0.0.0.0 --port ${PORT:-7860}"]
