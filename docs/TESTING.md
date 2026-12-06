# Testing

| Suite | Location | Runs against | Count |
|---|---|---|---|
| AI unit tests | `ai/tests/test_ai.py` | pure Python | 17 |
| API tests | `apps/api/app/tests/` | **real PostgreSQL** migrated by Alembic; memory email backend; temp storage; no network | 34 |
| Frontend unit/component tests | `apps/web/tests/unit/` | Vitest + Testing Library (jsdom) | 16 |
| End-to-end | `apps/web/tests/e2e/` | Playwright → Next.js production build → FastAPI → PostgreSQL | 4 (desktop + mobile) |
| Model evaluation | `ai/evaluation/` | synthetic data | reports in `docs/` |

## Running

```bash
PYTHONPATH=. pytest ai/tests -q
cd apps/api && TEST_DATABASE_URL=postgresql+psycopg://…/shelfscanner_test pytest -q   # the schema is dropped and re-migrated
cd apps/web && npm run typecheck && npm run lint && npm test
./scripts/e2e.sh            # PW_CHROME_PATH=/usr/bin/google-chrome to use a system Chrome
```

## What's covered

- **Auth:** registration validation and duplicates, hashing, verification single use, login by email or username, logout revoking server-side, uniform errors, lockout, rate limiting, CSRF enforcement, refresh rotation and reuse detection, reset flow and expiry, change password revoking other sessions, unverified users blocked from scanning.
- **Data isolation:** another user gets 404 for scans, scan images, library entries, collections and notifications.
- **Permissions:** user / moderator / admin matrix across admin routes and settings; admin self-lockout guard.
- **Uploads:** non-images, wrong MIME types, tiny images.
- **AI pipeline:** recognition of a simulated photo end to end through the API (including confirmation into the library); an unknown book returns `uncertain` with no best match; ISBN checksum, conversion and noisy-OCR extraction; embedding shapes; geometric verification separating true and false covers; ranking metrics; content/CF/hybrid behaviour and cold start.
- **Features:** catalog filters, CRUD, soft delete, library and progress, goals, collections, recommendations, keyword/semantic search, suggestions, history, assistant (retrieval-only + SSE stream), notifications, moderation, dashboard numbers from the DB, error envelope, health, worker jobs.
- **E2E:** register → verify via email link → onboarding → scan upload → recognition → confirm → library → recommendations → forgot/reset password → sign in with the new password → sign out → protected-route redirect; mobile tab-bar navigation.

## Not covered yet

Load testing; the S3 adapter against a live bucket; LLM providers against live APIs (the code paths are exercised only up to the HTTP call); visual regression snapshots.
