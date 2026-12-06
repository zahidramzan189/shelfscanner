#!/usr/bin/env bash
# Run the Playwright end-to-end suite against a freshly migrated + seeded database.
# Requirements: PostgreSQL reachable at E2E_DATABASE_URL, Python deps, Node deps, a Chrome/Chromium.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
export E2E_DATABASE_URL="${E2E_DATABASE_URL:-postgresql+psycopg://shelf:shelf@localhost:5432/shelfscanner_e2e}"
export E2E_RUN_ID="${E2E_RUN_ID:-$(date +%s)}"
STORAGE="$(mktemp -d)"

cd "$ROOT/apps/api"
export DATABASE_URL="$E2E_DATABASE_URL" ENVIRONMENT=test EMAIL_BACKEND=memory STORAGE_LOCAL_DIR="$STORAGE" METADATA_PROVIDERS="" \
       FRONTEND_URL=http://localhost:3000 RATE_LIMIT_LOGIN=100/60
python3 - <<'PY'
import os
from sqlalchemy import create_engine, text
e = create_engine(os.environ["DATABASE_URL"])
with e.begin() as c:
    c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
PY
alembic upgrade head
python3 -m app.seed
uvicorn app.main:app --port 8000 --log-level warning &
API_PID=$!

cd "$ROOT/apps/web"
API_INTERNAL_URL=http://localhost:8000 npx next build >/dev/null
npx next start -p 3000 &
WEB_PID=$!
trap 'kill $API_PID $WEB_PID 2>/dev/null; rm -rf "$STORAGE"' EXIT

for i in $(seq 1 60); do
  curl -sf http://localhost:3000/api/v1/health >/dev/null && break
  sleep 1
done
npx playwright test "$@"
