# ShelfScanner

Photograph a book. ShelfScanner identifies it, shows its evidence and how sure it is, and lets you keep it in a personal library with reading tracking, recommendations, semantic search and a grounded AI assistant.

**Stack:** Next.js 15 (App Router, TypeScript, Tailwind, Framer Motion) · FastAPI · SQLAlchemy 2 + Alembic · PostgreSQL (+ pgvector) · Redis (optional) · OpenCV, Tesseract OCR, scikit-learn · Docker.

## What actually works (verified in this repository)

| Area | Status | Evidence |
|---|---|---|
| Auth: register, email verification, login (email or username), remember-me, logout, refresh-token rotation with reuse detection, forgot/reset password, change password, session list and revocation, lockout, rate limiting, CSRF | ✅ | `apps/api/app/tests/test_auth.py` (13 tests) |
| Book recognition: validation → cover detection → embeddings → ORB + RANSAC geometric verification → OCR + ISBN → calibrated fusion → confident / possible / uncertain | ✅ | `docs/MODEL_EVALUATION.md`, API + E2E tests |
| Catalog with editions, ISBN-10/13 validation, duplicate detection, Open Library / Google Books import | ✅ | `test_book_write_requires_permission_and_validates` |
| Library, statuses, progress log, ratings, notes, favorites, collections, yearly/monthly goals | ✅ | `test_library_*`, `test_collections_are_private` |
| Recommendations: content-based, item-item CF, hybrid, popularity cold start, with reasons | ✅ | offline eval in `docs/eval_recommendations.json` |
| Keyword (PostgreSQL full-text) and semantic (vector) search, filters, suggestions, history | ✅ | `test_search_*` |
| AI assistant with RAG over the catalog, streaming (SSE), history, daily limits; honest retrieval-only mode when no LLM key | ✅ | `test_assistant_*` |
| Notifications (in-app + email), preferences, background jobs (retention, reminders, token purge) | ✅ | `test_notifications`, `test_worker_jobs` |
| Admin console: overview, users/roles, books + cover upload + ISBN import, scan analytics, models + health, system, API usage, errors, moderation, audit log, platform settings | ✅ | `test_admin_*`, `test_moderation_flow` |
| Frontend: 39 routes, responsive with mobile tab bar, CSS-3D books (drag to turn), 3D cover carousel and shelves, tilt cards, animated aurora backgrounds, reduced-motion aware | ✅ | `next build`, ESLint, 16 Vitest tests, 4 Playwright E2E tests in Chrome |

Test totals at delivery: **17 AI tests + 34 API tests (real PostgreSQL) + 16 frontend unit tests + 4 end-to-end tests**, all passing.

### Honest limitations
- **Recognition accuracy is measured on synthetic data.** Real cover art is copyrighted, so the dev catalog uses generated covers and simulated phone photos. Results (see `docs/MODEL_EVALUATION.md`) say nothing about arbitrary real-world photos. The admin dashboard tracks the real-world signal: how often users confirm the top guess.
- **The default text embedder is a lexical baseline**, not a neural model. Install `requirements-ml-extra.txt` and set `TEXT_EMBEDDER=minilm` for true semantic embeddings (then re-index).
- **Docker images and the pgvector code path were not executed in the build sandbox** (no Docker daemon, no pgvector binary there). Both are exercised by the CI workflow (`.github/workflows/ci.yml`). Everything else was run.
- Google OAuth is not implemented. Pricing is not implemented (no plans exist), so there is no pricing page.

## Quick start (Docker)

```bash
cp .env.example .env          # set SECRET_KEY and POSTGRES_PASSWORD at least
docker compose up --build -d
docker compose exec api alembic upgrade head
docker compose exec -e SEED_ADMIN_PASSWORD='choose-a-strong-one' api python -m app.seed --admin-email you@example.com
```

- App: http://localhost:3000 · API docs: http://localhost:8000/api/v1/docs · Dev mailbox (verification and reset emails): http://localhost:8025

## Quick start (local, no Docker)

Requirements: Python 3.12+, Node 22, PostgreSQL 15+, Tesseract (`apt install tesseract-ocr` / `brew install tesseract`).

```bash
createdb shelfscanner
pip install -r apps/api/requirements-dev.txt
cd apps/api && cp ../../.env.example .env   # set DATABASE_URL, SECRET_KEY; EMAIL_BACKEND=console prints emails to the log
alembic upgrade head && SEED_ADMIN_PASSWORD='…' python -m app.seed --admin-email you@example.com --demo-users 20
uvicorn app.main:app --reload --port 8000

cd ../web && npm install && npm run dev      # http://localhost:3000
```

**Windows:** after the one-time setup, `powershell -ExecutionPolicy Bypass -File scripts\dev.ps1` opens the API and the web app in two windows. If your sample covers were generated before Windows fonts were supported, refresh them with `python -m app.seed --recreate-covers`. If the browser shows *"Cannot read properties of undefined (reading 'call')"*, a service worker from another app on `localhost:3000` is interfering. ShelfScanner ships a `public/sw.js` that removes it automatically: reload the page twice.

`--demo-users` creates synthetic readers named `demo_reader_*` so collaborative filtering has data. Development only.

## Repository layout

```
ai/                 AI/ML package: preprocessing, computer_vision, ocr, embeddings, recognition,
                    recommendations, semantic_search, evaluation, inference, datasets, tests
apps/api/           FastAPI app (api/v1 routers, core, models, schemas, services, workers, tests) + Alembic
apps/web/           Next.js app (app/ routes, components/, features/, hooks/, lib/, tests/unit, tests/e2e)
docs/               Architecture, schema, API, AI pipeline, evaluation reports, security, deployment, …
scripts/e2e.sh      Spins up API + web against a fresh DB and runs Playwright
docker-compose.yml  db (pgvector) · redis · mailpit · api · worker · web  (+ docker-compose.prod.yml)
```

## Documentation

[Architecture](docs/PROJECT_ARCHITECTURE.md) · [Database schema](docs/DATABASE_SCHEMA.md) · [API](docs/API_DOCUMENTATION.md) · [AI/ML pipeline](docs/AI_ML_PIPELINE.md) · [Model evaluation](docs/MODEL_EVALUATION.md) · [Authentication](docs/AUTHENTICATION.md) · [Security](docs/SECURITY.md) · [Deployment](docs/DEPLOYMENT.md) · [Development guide](docs/DEVELOPMENT_GUIDE.md) · [Testing](docs/TESTING.md) · [Environment variables](docs/ENVIRONMENT_VARIABLES.md) · [Contributing](CONTRIBUTING.md)
