# Environment variables

The API reads these through `app/core/config.py` (pydantic-settings; case-insensitive; `.env` in `apps/api` or the repo root). List values are comma-separated.

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | `development`, `test` or `production`. Production refuses to start with unsafe settings. |
| `SECRET_KEY` | dev placeholder | ≥ 32 chars. Signs JWTs and HMACs stored tokens. **Rotating it signs everyone out.** |
| `DATABASE_URL` | `postgresql+psycopg://shelf:shelf@localhost:5432/shelfscanner` | SQLAlchemy URL |
| `USE_PGVECTOR` | `false` | Use `vector` columns + HNSW (must match the value used when migrating) |
| `REDIS_URL` | — | Shared rate limiting and job locks |
| `FRONTEND_URL` | `http://localhost:3000` | Used to build links in emails |
| `CORS_ORIGINS` | `http://localhost:3000` | Allowed browser origins |
| `COOKIE_SECURE` | `false` | `true` behind HTTPS (required in production) |
| `COOKIE_DOMAIN` | — | Set when web and API are on different subdomains |
| `ACCESS_TOKEN_MINUTES` / `REFRESH_TOKEN_DAYS` / `SESSION_REFRESH_HOURS` | 15 / 30 / 24 | Token lifetimes ("remember me" uses `REFRESH_TOKEN_DAYS`) |
| `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` | 5 / 15 | Lockout policy |
| `EMAIL_TOKEN_HOURS` / `RESET_TOKEN_MINUTES` | 24 / 30 | Link lifetimes |
| `RATE_LIMIT_LOGIN`, `RATE_LIMIT_REGISTER`, `RATE_LIMIT_PASSWORD_EMAIL`, `RATE_LIMIT_SCAN` | `10/60`, `5/600`, `5/900`, `30/3600` | `count/seconds` |
| `STORAGE_BACKEND` | `local` | `local` or `s3` |
| `STORAGE_LOCAL_DIR` | `./storage` | Local storage root |
| `S3_BUCKET`, `S3_ENDPOINT_URL`, `S3_REGION` | — | S3-compatible storage (credentials via the standard AWS variables) |
| `MAX_UPLOAD_MB` | 10 | Upload cap |
| `SCAN_IMAGE_RETENTION_DAYS` | 90 | Default retention (admins can override in Platform settings) |
| `EMAIL_BACKEND` | `console` | `console`, `smtp` or `memory` (tests) |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_USE_TLS`, `EMAIL_FROM` | — | SMTP delivery |
| `METADATA_PROVIDERS` | `openlibrary,googlebooks` | Order of ISBN lookups; empty disables network lookups |
| `GOOGLE_BOOKS_API_KEY` | — | Optional, raises Google Books quotas |
| `METADATA_TIMEOUT_SECONDS` | 6 | Per-request timeout |
| `LLM_PROVIDER` | `none` | `anthropic` or `openai` (any OpenAI-compatible API) |
| `LLM_MODEL`, `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MAX_TOKENS` | — | Assistant provider settings |
| `ASSISTANT_DAILY_MESSAGE_LIMIT` | 50 | Per-user daily cap (overridable in Platform settings) |
| `IMAGE_EMBEDDER` | `cover-features` | or `clip` (needs ml-extra) |
| `TEXT_EMBEDDER` | `lexical-hash` | or `minilm` (needs ml-extra) |
| `OCR_ENGINE` | `auto` | `auto`, `tesseract` or `easyocr` |
| `LOG_LEVEL`, `LOG_JSON` | `INFO`, `false` | JSON logs recommended in production |
| `SEED_ADMIN_PASSWORD` | — | Used by `python -m app.seed --admin-email …` |
| `SEED_DEMO_PASSWORD` | random | Password for synthetic demo readers |
| `TEST_DATABASE_URL` | `…/shelfscanner_test` | Used by the API test suite (the schema is dropped) |

## Frontend (Next.js)

| Variable | When | Description |
|---|---|---|
| `API_INTERNAL_URL` | **build time** | Target of the `/api/*` rewrite (e.g. `http://api:8000`) |
| `NEXT_PUBLIC_CONTACT_EMAIL` | build time | Shown on the Contact page |
| `NEXT_PUBLIC_REPO_URL` | build time | Optional "Report a bug" link |

## Docker Compose only

`POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` for the database container.
