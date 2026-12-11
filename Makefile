SHELL := /bin/sh
export PATH := $(CURDIR)/.tools/bin:$(PATH)
PYTHON := $(CURDIR)/.venv/bin/python

.PHONY: setup migrate api web test types build
setup:
	python3 -m venv .venv
	.venv/bin/pip install -r backend/requirements.lock
	.venv/bin/pip install --no-deps -e backend
	npm ci --prefix frontend

migrate:
	.venv/bin/alembic -c backend/alembic.ini upgrade head

api:
	.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000

web:
	npm run dev --prefix frontend

test:
	.venv/bin/pytest backend/tests -q
	.venv/bin/ruff check --config backend/pyproject.toml backend/app backend/tests scripts
	npm run build --prefix frontend

types:
	$(PYTHON) scripts/export_openapi.py
	npm run generate:api --prefix frontend

build:
	npm run build --prefix frontend

DOCKER ?= docker
DOCKER_COMPOSE := $(DOCKER) compose --env-file deploy/.env -f deploy/compose.yaml
.PHONY: docker-init docker-config docker-up docker-down docker-logs docker-ps docker-smoke
docker-init:
	sh scripts/docker-init.sh

docker-config: docker-init
	$(DOCKER_COMPOSE) config --quiet

docker-up: docker-config
	$(DOCKER_COMPOSE) up --build --detach --wait --wait-timeout 180

docker-down:
	$(DOCKER_COMPOSE) down

docker-logs:
	$(DOCKER_COMPOSE) logs --follow --tail=100

docker-ps:
	$(DOCKER_COMPOSE) ps --all

docker-smoke:
	$(DOCKER_COMPOSE) exec -T api python - < scripts/docker-smoke.py
