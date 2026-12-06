# Development guide

## Setup

```bash
# backend (from repo root)
pip install -r apps/api/requirements-dev.txt          # add requirements-ml-extra.txt for CLIP/MiniLM/EasyOCR
createdb shelfscanner && createdb shelfscanner_test
cp .env.example apps/api/.env                         # DATABASE_URL, SECRET_KEY (≥32 chars), EMAIL_BACKEND=console
cd apps/api && alembic upgrade head && python -m app.seed --demo-users 20
uvicorn app.main:app --reload --port 8000

# frontend
cd apps/web && npm install && npm run dev             # proxies /api to API_INTERNAL_URL (default localhost:8000)
```

With `EMAIL_BACKEND=console`, verification and reset links are printed in the API log. With Docker Compose they go to Mailpit at http://localhost:8025.

The API finds the shared `ai/` package automatically (`app/__init__.py` adds the repo root to `sys.path`). For scripts run from the repo root, use `PYTHONPATH=.`.

## Conventions

- **Backend:** routers are thin (validation, auth deps, response shaping); business rules live in `services/`; pure ML code lives in `ai/` with no FastAPI/SQLAlchemy imports. Raise `AppError` subclasses, never `HTTPException`, so errors keep one shape.
- **Schema changes:** edit models → `alembic revision --autogenerate -m "…"` → review the file → `alembic upgrade head` → `alembic check` must be clean.
- **Frontend:** pages fetch through `useApi` / `api()`. Components in `components/` are generic; feature components live in `features/`. Every list has loading, empty and error states. Copy is sentence case and plain-spoken.
- **Design tokens:** colours, fonts and shadows in `tailwind.config.ts`. Use `cloth` (primary), `brass` (AI/scan moments only), `ink` and `paper`. Chart colours come from `SERIES` in `components/charts/Charts.tsx`, which is CVD-validated.

## Useful commands

```bash
make test        # AI + API + frontend checks
make e2e         # full-stack Playwright run (needs Chrome; PW_CHROME_PATH to use a system Chrome)
make eval        # regenerate docs/eval_*.json
python -m app.workers.scheduler --once reading_reminders
```

## Adding a model

1. Implement `ImageEmbedder` / `TextEmbedder` (same dimension, or add a migration for a new one) with a unique `name@version`.
2. Register it in the `get_*_embedder()` factory behind an env flag.
3. Re-index, run `make eval`, compare against the committed reports, and update MODEL_EVALUATION.md.
