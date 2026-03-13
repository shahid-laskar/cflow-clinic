# ClinicFlow Backend — Multi-stage Dockerfile
#
# Stages:
#   base        → Common Python setup
#   development → With hot reload, dev tools
#   production  → Minimal, non-root, no dev tools

# ── Base Stage ────────────────────────────────────────────────────────────────
FROM python:3.12-slim AS base

# Install system dependencies
# libpq-dev: PostgreSQL client library (needed by psycopg2)
# curl:       Used in healthcheck
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv (fast Python package installer)
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

WORKDIR /app

# Copy dependency files first (better Docker layer caching)
COPY pyproject.toml ./

# Install dependencies into the system Python (not a venv inside container)
RUN uv pip install --system -e ".[dev]"

# ── Development Stage ─────────────────────────────────────────────────────────
FROM base AS development

# Copy source code
COPY . .

# Expose port
EXPOSE 8000

# Run with hot reload
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--reload", \
     "--reload-dir", "app", \
     "--log-level", "info"]

# ── Production Stage ──────────────────────────────────────────────────────────
FROM base AS production

# Create non-root user (security best practice)
RUN groupadd --gid 1001 clinicflow && \
    useradd --uid 1001 --gid clinicflow --shell /bin/bash --create-home clinicflow

# Copy source code
COPY . .

# Change ownership
RUN chown -R clinicflow:clinicflow /app

# Switch to non-root user
USER clinicflow

EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health/liveness || exit 1

# Run with multiple workers in production
# Workers = (2 × CPU_count) + 1 is the gunicorn recommendation
# For a 2-core server: 5 workers
CMD ["uvicorn", "app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "4", \
     "--log-level", "info", \
     "--no-access-log"]
