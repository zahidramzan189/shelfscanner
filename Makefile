.PHONY: dev-api dev-web migrate seed test test-api test-web e2e eval

export PYTHONPATH := $(CURDIR)

dev-api:      ## FastAPI with reload
	cd apps/api && uvicorn app.main:app --reload --port 8000
dev-web:      ## Next.js dev server
	cd apps/web && npm run dev
migrate:
	cd apps/api && alembic upgrade head
seed:
	cd apps/api && python -m app.seed
test: test-api test-web
test-api:
	pytest ai/tests -q && cd apps/api && pytest -q
test-web:
	cd apps/web && npm run typecheck && npm run lint && npm test
e2e:
	./scripts/e2e.sh
eval:         ## regenerate the evaluation reports in docs/
	python -m ai.evaluation.recognition_eval --photos 1 --out docs/eval_recognition.json
	python -m ai.evaluation.recommendation_eval --users 300 --k 10 --out docs/eval_recommendations.json
