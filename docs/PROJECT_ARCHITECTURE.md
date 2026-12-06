# Architecture

```mermaid
flowchart LR
  B[Browser / phone] -->|HTTPS, same origin| W[Next.js web\nApp Router, SSR shell]
  W -->|/api/* rewrite| A[FastAPI API\n/api/v1]
  A --> P[(PostgreSQL\n+ pgvector)]
  A --> R[(Redis\nrate limits, job locks)]
  A --> S[(Object storage\nlocal FS or S3)]
  A --> AI[[ai package\nCV · OCR · embeddings · recsys]]
  A -.optional.-> L[LLM provider\nAnthropic / OpenAI-compatible]
  A -.optional.-> M[Open Library / Google Books]
  K[Worker\nscheduler] --> P
  K --> S
  A --> E[SMTP]
```

## Key decisions

| Decision | Why |
|---|---|
| **Next.js proxies `/api` to FastAPI** (rewrite) | The browser sees one origin, so auth uses first-party `HttpOnly; SameSite=Lax` cookies with no CORS credential juggling, and tokens never touch JavaScript. |
| **Cookie sessions = short JWT access token + opaque rotating refresh token stored hashed** | Stateless fast path, plus server-side revocation (each JWT carries a session ID checked on every request), so logout and "sign out other devices" are immediate. |
| **Sync SQLAlchemy 2.0 with FastAPI's threadpool** | CPU-bound CV work dominates request time; async DB drivers would add complexity without throughput gains. |
| **The `ai/` package is framework-free** | Pipelines take plain inputs (bytes, arrays, a `CatalogView` protocol) so they can be unit-tested, evaluated offline and reused by scripts and workers. |
| **Recognition = several independent kinds of evidence, fused** | No single signal is reliable: OCR fails on stylised covers, global embeddings confuse similar layouts, ISBNs are often not visible. Geometric verification (ORB + RANSAC) is the strongest same-cover signal; calibrated noisy-OR fusion keeps uncertainty explicit. |
| **Embeddings behind interfaces with model IDs stored per vector** | Swap baseline ↔ CLIP/MiniLM without schema changes; vectors from different models are never compared. |
| **pgvector optional** | Production uses `vector` columns + HNSW indexes; dev/test without the extension falls back to JSON columns + in-process NumPy search (fine up to ~100k vectors). |
| **Background work = one small scheduler process** | Jobs are periodic and idempotent (retention, reminders, token purge); a Redis lock prevents double runs. No Celery broker is needed. Recognition runs inline (≈0.5–2.5 s) so the UI gets the result in the same request. |
| **Soft deletes for books, users, scans** | Keeps reading history and audit trails consistent. |

## Request lifecycle

1. Middleware assigns a request ID, adds security headers, records route-template usage stats (`api_request_logs`).
2. Dependencies: DB session → auth (JWT + live session check) → CSRF (double-submit, unsafe methods) → permission or verified-email checks → rate limit.
3. Router → service layer (business rules) → models. Routers hold no business logic.
4. Errors are mapped to `{"error": {code, message, details, request_id}}`; unhandled exceptions are logged with the request ID and returned as a generic 500.

## Backend modules

| Module | Responsibility |
|---|---|
| `core/` | settings (fail-fast production checks), DB engine, security primitives, error mapping, rate limiter, logging, portable `Embedding` type |
| `models/` | 41 tables (see DATABASE_SCHEMA.md) |
| `services/auth.py` | registration, verification, authentication, lockout, sessions, rotation and reuse detection, password reset/change |
| `services/catalog.py` | book upsert with ISBN validation and duplicate detection, cover processing and indexing, provider import, in-process catalog index cache, `DbCatalogView` |
| `services/scanner.py` | upload (re-encode, strip metadata), recognition orchestration, confirm/correct/reject, retention-aware deletion |
| `services/recommendations.py` | implicit-feedback matrix, CF model cache, hybrid generation, persistence, similar books |
| `services/search.py` | full-text and semantic search, suggestions, history |
| `services/assistant.py` | retrieval, provider streaming (Anthropic / OpenAI-compatible), retrieval-only mode, quotas |
| `services/analytics.py` | dashboard and admin aggregates from real rows |
| `workers/` | scheduled jobs with run records in `background_jobs` |

## Frontend structure

- `app/(public)` marketing pages · `app/(auth)` auth flows · `app/(app)` authenticated app inside `AppShell` (sidebar on desktop, drawer + bottom tab bar on mobile) · `app/(app)/admin` console.
- `lib/api.ts` typed fetch with CSRF header and one silent refresh on 401 · `lib/auth.tsx` session context · `hooks/useApi.ts` loading/error/data with stale-response protection.
- `middleware.ts` only redirects signed-out visitors for UX; authorization is enforced by the API on every call.
- Design tokens live in `tailwind.config.ts`; the chart palette was validated for colour-vision deficiency and contrast (see `components/charts/Charts.tsx`).
