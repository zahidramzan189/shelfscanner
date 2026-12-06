# Contributing

1. Read `docs/DEVELOPMENT_GUIDE.md` and get `make test` passing locally.
2. Create a branch. Keep changes focused; one concern per pull request.
3. Backend changes need tests in `apps/api/app/tests` (real database, no DB mocks). Schema changes need an Alembic migration and a clean `alembic check`.
4. ML changes need an updated evaluation run (`make eval`) and an honest note in `docs/MODEL_EVALUATION.md`. Never report metrics that weren't produced by the harness.
5. Frontend changes: `npm run typecheck && npm run lint && npm test`. Every new view needs loading, empty and error states, keyboard access and a mobile layout.
6. No secrets in code, fixtures or screenshots.

Commit messages: imperative mood, short subject line (≤ 72 chars), body explains *why*.
