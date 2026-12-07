# syntax=docker/dockerfile:1.7
# Build context: repository root (the API imports the shared ./ai package).
FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 PYTHONPATH=/app
RUN apt-get update && apt-get install -y --no-install-recommends \
        tesseract-ocr tesseract-ocr-eng libgl1 libglib2.0-0 curl fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY apps/api/requirements.txt ./requirements.txt
RUN pip install -r requirements.txt

FROM base AS runtime
RUN useradd --create-home --uid 10001 shelf
COPY ai ./ai
COPY apps/api/app ./app
COPY apps/api/alembic ./alembic
COPY apps/api/alembic.ini ./alembic.ini
COPY docs/eval_*.json ./docs/
RUN mkdir -p /app/storage && chown -R shelf:shelf /app/storage
USER shelf
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD curl -fsS http://localhost:8000/api/v1/health || exit 1
CMD sh -c "alembic upgrade head && python -m app.seed --recreate-covers --admin-email \"$SEED_ADMIN_EMAIL\" ; exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips '*' --workers 1"
