"""
ClinicFlow — Health Check Endpoints

Two endpoints:
  /health/liveness  → Is the process alive? (for Kubernetes liveness probe)
  /health/readiness → Is the app ready to serve traffic? (checks DB + Redis)

Why two endpoints?
  Liveness: Just return 200. If this fails, restart the container.
  Readiness: Check real dependencies. If this fails, stop sending traffic here
             (but don't restart — the DB being slow isn't the app's fault).

Usage in docker-compose.yml:
  healthcheck:
    test: ["CMD", "curl", "-f", "http://localhost:8000/health/liveness"]
    interval: 30s
    timeout: 5s
    retries: 3
"""

import time
from typing import Any

from fastapi import APIRouter
from sqlalchemy import text

from app.core.config import settings
from app.core.database import async_engine
from app.core.logging import get_logger

router = APIRouter(prefix="/health", tags=["health"])
log = get_logger(__name__)

# Track startup time for uptime calculation
_start_time = time.time()


@router.get("/liveness")
async def liveness() -> dict[str, str]:
    """
    Liveness probe — confirms the process is running.
    Returns 200 immediately with no external checks.
    If this endpoint doesn't respond, the container is dead.
    """
    return {"status": "alive"}


@router.get("/readiness")
async def readiness() -> dict[str, Any]:
    """
    Readiness probe — confirms the app can serve traffic.
    Checks database connectivity.

    Returns 200 if ready, 503 if any dependency is down.
    """
    checks: dict[str, str] = {}
    all_ok = True

    # ── Database check ────────────────────────────────────────────────────────
    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception as e:
        log.error("health_check_db_failed", error=str(e))
        checks["database"] = f"error: {type(e).__name__}"
        all_ok = False

    # ── Redis check (optional — graceful if Redis not configured) ─────────────
    try:
        import redis.asyncio as aioredis  # type: ignore[import]

        r = aioredis.from_url(settings.REDIS_URL, socket_connect_timeout=2)
        await r.ping()
        await r.aclose()
        checks["redis"] = "ok"
    except ImportError:
        checks["redis"] = "skipped (redis not installed)"
    except Exception as e:
        log.warning("health_check_redis_failed", error=str(e))
        checks["redis"] = f"error: {type(e).__name__}"
        # Redis failure is a warning, not a fatal readiness failure
        # (reminders will queue but API still works)

    uptime_seconds = int(time.time() - _start_time)

    response = {
        "status": "ready" if all_ok else "degraded",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "uptime_seconds": uptime_seconds,
        "checks": checks,
    }

    if not all_ok:
        from fastapi import HTTPException

        raise HTTPException(status_code=503, detail=response)

    return response
