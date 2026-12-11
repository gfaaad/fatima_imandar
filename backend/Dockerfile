# Build from the repository root:  docker build -f backend/Dockerfile -t argus-api .
# (the API reads ../RAG for the regulatory corpus, so the context must be the repo root)
FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 HF_HOME=/app/.cache/hf
WORKDIR /app/backend
RUN apt-get update && apt-get install -y --no-install-recommends curl && rm -rf /var/lib/apt/lists/*

COPY backend/requirements.txt ./requirements.txt
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY backend/ ./
COPY RAG/documents /app/RAG/documents
COPY RAG/ingest.py /app/RAG/ingest.py

RUN useradd --create-home --uid 10001 argus \
    && mkdir -p /app/RAG/chroma_db /app/backend/storage /app/.cache \
    && chown -R argus:argus /app
USER argus

EXPOSE 8001
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8001/api/v1/health || exit 1
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001", "--proxy-headers"]
