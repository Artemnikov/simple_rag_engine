SHELL := /bin/bash
COMPOSE := docker compose -f infra/docker-compose.yml --env-file .env

.PHONY: help
help:
	@echo "Default workflow: infra in Docker, api/worker/web on host (uses host GPU)."
	@echo ""
	@echo "  install      uv sync + pnpm install"
	@echo "  up           start qdrant + postgres + redis (infra only)"
	@echo "  down         stop infra"
	@echo "  logs         tail infra logs"
	@echo "  ps           list services"
	@echo "  migrate      apply Alembic schema"
	@echo ""
	@echo "Run app locally (three terminals):"
	@echo "  api          uvicorn (apps/api/app.main:app, GPU on host)"
	@echo "  worker       celery worker (GPU on host)"
	@echo "  web          next dev (apps/web)"
	@echo ""
	@echo "Optional fully containerised stack (requires NVIDIA Container Toolkit):"
	@echo "  up-full      up + build & start api + worker + web containers"
	@echo "  down-full    stop everything including app containers"
	@echo ""
	@echo "Quality:"
	@echo "  fmt          ruff format"
	@echo "  lint         ruff check + mypy"
	@echo "  test         pytest"
	@echo "  eval         run Ragas eval on golden set"
	@echo "  eval-diff    diff two eval runs (A=…, B=…)"

.PHONY: install
install:
	uv sync --all-extras
	pnpm install

.PHONY: up
up:
	$(COMPOSE) up -d qdrant postgres redis
	$(COMPOSE) ps

.PHONY: down
down:
	$(COMPOSE) down

.PHONY: logs
logs:
	$(COMPOSE) logs -f --tail=100

.PHONY: ps
ps:
	$(COMPOSE) ps

.PHONY: up-full
up-full:
	$(COMPOSE) --profile full up -d --build
	$(COMPOSE) --profile full ps

.PHONY: down-full
down-full:
	$(COMPOSE) --profile full down

API_PORT ?= 8000
.PHONY: api
api:
	uv run uvicorn app.main:app --app-dir apps/api --reload --host 0.0.0.0 --port $(API_PORT)

.PHONY: worker
worker:
	uv run celery -A worker.celery_app:celery_app worker -Q ingest --concurrency=1 -l INFO

.PHONY: web
web:
	pnpm --filter web dev

.PHONY: fmt
fmt:
	uv run ruff format .

.PHONY: lint
lint:
	uv run ruff check .
	uv run mypy packages apps

.PHONY: test
test:
	uv run pytest

.PHONY: migrate
migrate:
	uv run alembic -c apps/api/alembic.ini upgrade head

.PHONY: eval
eval:
	uv run --group eval python eval/run_eval.py

.PHONY: eval-diff
eval-diff:
	@if [ -z "$(A)" ] || [ -z "$(B)" ]; then echo "Usage: make eval-diff A=runA.json B=runB.json"; exit 1; fi
	uv run python eval/diff.py $(A) $(B)
