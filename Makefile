# User Registration API — developer commands.
# Everything runs through uv (https://docs.astral.sh/uv/).

.DEFAULT_GOAL := help

.PHONY: help install lock run test-unit test-integration test-e2e test-all cov \
        lint format format-check typecheck security quality check \
        up down logs build start stop stack-logs clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| sort \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

install: ## Sync dependencies (creates .venv)
	uv sync

lock: ## Refresh the lockfile
	uv lock

# --- Run -------------------------------------------------------------------
run: ## Run the API locally (http://localhost:8000)
	uv run uvicorn user_registration_api.main:app --reload

# --- Tests -----------------------------------------------------------------
test-unit: ## Run unit tests
	uv run pytest tests/unit -x -q

test-integration: ## Run integration tests against an ephemeral PostgreSQL
	docker compose -f docker/compose.test.yml up -d --wait
	uv run pytest tests/integration -m integration; \
		status=$$?; \
		docker compose -f docker/compose.test.yml down; \
		exit $$status

test-e2e: ## Run end-to-end BDD tests against the real stack (PostgreSQL + Mailpit)
	docker compose -f docker/compose.test.yml up -d --wait
	uv run pytest tests/e2e -m e2e; \
		status=$$?; \
		docker compose -f docker/compose.test.yml down; \
		exit $$status

test-all: ## Run the whole test suite
	uv run pytest

cov: ## Run unit tests with a coverage report
	uv run pytest tests/unit --cov --cov-report=term-missing --cov-report=html

# --- Quality ---------------------------------------------------------------
lint: ## Lint with ruff
	uv run ruff check .

format: ## Format with ruff
	uv run ruff format .

format-check: ## Check formatting without writing
	uv run ruff format --check .

typecheck: ## Type-check with mypy (strict)
	uv run mypy user_registration_api

security: ## Security scan with bandit
	uv run bandit -r user_registration_api -q

quality: lint format-check typecheck security ## Run all static quality checks

check: quality ## Full local gate: quality + ALL tests (integration included; spins up PostgreSQL)
	docker compose -f docker/compose.test.yml up -d --wait
	uv run pytest; \
		status=$$?; \
		docker compose -f docker/compose.test.yml down; \
		exit $$status

# --- Local infrastructure for `make run` (Docker) --------------------------
up: ## Start local infrastructure (PostgreSQL + Mailpit) for `make run`
	docker compose -f docker/compose.local.yml up -d

down: ## Stop local infrastructure
	docker compose -f docker/compose.local.yml down

logs: ## Tail local infrastructure logs
	docker compose -f docker/compose.local.yml logs -f

# --- Deliverable stack: the whole app in containers (compose.yaml) ---------
build: ## Build the application Docker image
	docker compose build

start: ## Start the full stack (API + PostgreSQL + Mailpit) in the background
	docker compose up -d

stop: ## Stop the full stack and remove its containers
	docker compose down

stack-logs: ## Tail the full stack logs
	docker compose logs -f

# --- Housekeeping ----------------------------------------------------------
clean: ## Remove caches and build artifacts
	rm -rf .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml dist build
	find . -type d -name __pycache__ -exec rm -rf {} +
