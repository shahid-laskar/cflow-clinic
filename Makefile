# ClinicFlow — Developer Workflow Commands
# Usage: make <target>
# Requires: uv, PostgreSQL, Redis running

.PHONY: help dev worker beat test test-unit test-int lint format migrate upgrade downgrade seed clean

# ── Default ───────────────────────────────────────────────────────────────────
help:
	@echo ""
	@echo "  ClinicFlow Backend — Available Commands"
	@echo "  ───────────────────────────────────────"
	@echo "  make dev         Start uvicorn dev server with hot reload"
	@echo "  make worker      Start Celery worker (reminders, no-show detection)"
	@echo "  make beat        Start Celery Beat scheduler"
	@echo "  make test        Run all tests with coverage"
	@echo "  make test-unit   Run unit tests only (fast)"
	@echo "  make test-int    Run integration tests only (needs DB)"
	@echo "  make lint        Run ruff linter"
	@echo "  make format      Run ruff formatter"
	@echo "  make migrate     Create new migration (NAME=description)"
	@echo "  make upgrade     Apply all pending migrations"
	@echo "  make downgrade   Revert last migration"
	@echo "  make seed        Seed database with sample clinic + doctor data"
	@echo "  make clean       Remove __pycache__ and .pyc files"
	@echo ""

# ── Development Server ────────────────────────────────────────────────────────
dev:
	uv run uvicorn app.main:app \
		--host 0.0.0.0 \
		--port 8000 \
		--reload \
		--reload-dir app \
		--log-level info

# ── Celery Workers ────────────────────────────────────────────────────────────
worker:
	uv run celery -A app.workers.celery_app worker \
		--loglevel=info \
		--concurrency=4 \
		--queues=default,reminders,maintenance

beat:
	uv run celery -A app.workers.celery_app beat \
		--loglevel=info \
		--scheduler celery.beat:PersistentScheduler

# ── Testing ───────────────────────────────────────────────────────────────────
test:
	uv run pytest tests/ \
		--cov=app \
		--cov-report=term-missing \
		--cov-report=html:htmlcov \
		--cov-fail-under=70 \
		-v

test-unit:
	uv run pytest tests/unit/ -v --tb=short

test-int:
	uv run pytest tests/integration/ -v --tb=short

# ── Code Quality ─────────────────────────────────────────────────────────────
lint:
	uv run ruff check app/ tests/
	uv run mypy app/ --ignore-missing-imports

format:
	uv run ruff format app/ tests/
	uv run ruff check --fix app/ tests/

# ── Database Migrations ───────────────────────────────────────────────────────
# Usage: make migrate NAME="add_appointment_notes"
migrate:
	@if [ -z "$(NAME)" ]; then \
		echo "Error: Provide a name. Usage: make migrate NAME='description'"; \
		exit 1; \
	fi
	uv run alembic revision --autogenerate -m "$(NAME)"

upgrade:
	uv run alembic upgrade head

downgrade:
	uv run alembic downgrade -1

# Show current migration status
db-status:
	uv run alembic current
	uv run alembic history --verbose

# ── Database Seed ─────────────────────────────────────────────────────────────
seed:
	uv run python -m scripts.seed_db

# ── Cleanup ───────────────────────────────────────────────────────────────────
clean:
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete 2>/dev/null || true
	find . -name "*.pyo" -delete 2>/dev/null || true
	find . -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -name "htmlcov" -exec rm -rf {} + 2>/dev/null || true
	echo "Cleaned."
