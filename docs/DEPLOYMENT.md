# Deployment

## Required services

| Service | Notes |
|---|---|
| PostgreSQL 15+ with **pgvector** | `pgvector/pgvector:pg16` image, or a managed Postgres with the extension (Neon, Supabase, RDS, Cloud SQL). Set `USE_PGVECTOR=true` **before** running migrations. |
| Redis 7 | Optional but recommended with more than one API replica (rate limits, job locks) |
| Object storage | Local volume (single host) or any S3-compatible bucket (`STORAGE_BACKEND=s3`, install `boto3`) |
| SMTP | Verification, reset and security emails |
| LLM provider | Optional (`LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`) |

## Single host with Docker Compose

```bash
cp .env.example .env.production      # fill every secret
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production build
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production up -d db redis
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production run --rm api alembic upgrade head
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production run --rm \
  -e SEED_ADMIN_PASSWORD='…' api python -m app.seed --admin-email admin@yourdomain
docker compose -f docker-compose.yml -f docker-compose.prod.yml --env-file .env.production up -d
```

Put Caddy, nginx or a cloud load balancer in front of `web:3000` with TLS. Only `web` needs to be public; it proxies `/api` to `api:8000` on the internal network.

**Seeding in production:** the seed catalog uses generated placeholder covers labelled `seed:curated`. For a real deployment, import real books by ISBN in Admin → Books and upload licensed cover images, or skip `app.seed` and run only `seed_models`.

## Build / start / migrate commands

| What | Command |
|---|---|
| API image | `docker build -f apps/api/Dockerfile .` (context = repo root) |
| Web image | `docker build --build-arg API_INTERNAL_URL=http://api:8000 apps/web` |
| Migrate | `alembic upgrade head` (inside `apps/api` / the API container) |
| API | `uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --workers 2` |
| Worker | `python -m app.workers.scheduler` (exactly one instance) |
| Web | `node server.js` (Next standalone output) |

## Health checks

- `GET /api/v1/health`: liveness (process up)
- `GET /api/v1/health/ready`: readiness (DB query + storage writable)
- Admin → System: DB size, row counts, Redis, storage, job runs, API errors; Admin → AI models: model health

## Managed platforms

- **API + worker**: any container platform (Fly.io, Render, Railway, Cloud Run, ECS). Run the worker as a separate always-on service. Run `alembic upgrade head` as a release/pre-deploy command.
- **Web**: same container platform, or Vercel with `API_INTERNAL_URL` pointing at the public API URL (then set `CORS_ORIGINS` and `COOKIE_DOMAIN` appropriately).
- **CPU sizing**: recognition is CPU-bound (≈0.5–2.5 s per scan on one core, dominated by OCR). Start with 2 vCPU / 2 GB for the API.

## Backups

- `pg_dump -Fc` nightly with 14–30 days of retention, or use your provider's point-in-time recovery. **Test restores quarterly.**
- Back up the object-storage bucket (versioning or replication). Covers matter; scan photos are ephemeral by policy.
- Redis holds no durable data.

## Rollback

1. Images are immutable and tagged per commit, so redeploy the previous tag for `api`, `worker` and `web`.
2. If the release included a migration, run `alembic downgrade <previous_revision>` **only** if that migration is reversible and no new data depends on it. Otherwise roll forward with a fix.
3. Prefer expand/contract migrations (add columns → deploy → backfill → remove later) so a code rollback never needs a schema rollback.
