"""
ClinicFlow — FastAPI Application Entry Point

This file:
  1. Creates the FastAPI app instance
  2. Registers middleware (CORS, security headers, request ID, audit log)
  3. Registers all routers
  4. Sets up exception handlers (domain errors → HTTP responses)
  5. Manages startup/shutdown (lifespan)

Architecture note:
  Routers are kept thin — they validate input, call a service, return output.
  All business logic lives in app/services/.
  All DB queries live in app/repositories/.
"""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.exceptions import (  # noqa: E402
    AuthenticationError,
    AuthorizationError,
    BookingPolicyError,
    ClinicFlowError,
    ConflictError,
    InvalidStateTransitionError,
    NotFoundError,
    SlotUnavailableError,
    ValidationError,
)
from app.core.logging import configure_logging, get_logger
from app.routers import auth as auth_router
from app.routers import health

log = get_logger(__name__)


# ── Lifespan ──────────────────────────────────────────────────────────────────
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """
    Runs startup code before the app serves requests,
    and shutdown code after the last request is handled.

    This is the FastAPI 0.95+ way — replaces @app.on_event("startup").
    """
    # ── Startup ───────────────────────────────────────────────────────────────
    configure_logging()
    log.info(
        "clinicflow_starting",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.ENVIRONMENT,
    )

    # Verify database is reachable at startup
    from sqlalchemy import text

    from app.core.database import async_engine

    try:
        async with async_engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        log.info("database_connected")
    except Exception as e:
        log.error("database_connection_failed", error=str(e))
        # Don't crash — let /health/readiness report the failure
        # This allows the container to start even if DB is temporarily unavailable

    log.info("clinicflow_started", host="0.0.0.0", port=8000)

    yield  # App is running — handle requests

    # ── Shutdown ──────────────────────────────────────────────────────────────
    log.info("clinicflow_shutting_down")
    await async_engine.dispose()
    log.info("clinicflow_stopped")


# ── Application Factory ───────────────────────────────────────────────────────
def create_app() -> FastAPI:
    """
    Create and configure the FastAPI application.
    Using a factory function makes the app easier to test
    (create a fresh app per test, not a shared global).
    """
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description="Appointment Booking System for Indian Medical Clinics",
        docs_url="/docs" if settings.is_development else None,  # Hide Swagger in production
        redoc_url="/redoc" if settings.is_development else None,
        openapi_url="/openapi.json" if settings.is_development else None,
        lifespan=lifespan,
    )

    # ── CORS ─────────────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

    # ── Security Headers Middleware ───────────────────────────────────────────
    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):  # type: ignore[no-untyped-def]
        """
        Add security headers to every response.
        These headers defend against common web attacks.
        """
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-XSS-Protection"] = "1; mode=block"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        if settings.is_production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
        return response

    # ── Request ID Middleware ─────────────────────────────────────────────────
    @app.middleware("http")
    async def add_request_id(request: Request, call_next):  # type: ignore[no-untyped-def]
        """
        Generate a unique request ID and attach to response headers.
        Enables tracing a single request through logs.
        """
        import uuid

        import structlog

        request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    # ── Exception Handlers ────────────────────────────────────────────────────
    # Map domain exceptions to HTTP status codes + consistent JSON format
    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(ConflictError)
    async def conflict_handler(request: Request, exc: ConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(SlotUnavailableError)
    async def slot_unavailable_handler(request: Request, exc: SlotUnavailableError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(ValidationError)
    async def validation_error_handler(request: Request, exc: ValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422, content={"error": exc.message, "code": exc.code, "field": exc.field}
        )

    @app.exception_handler(BookingPolicyError)
    async def booking_policy_handler(request: Request, exc: BookingPolicyError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(InvalidStateTransitionError)
    async def state_transition_handler(
        request: Request, exc: InvalidStateTransitionError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(AuthenticationError)
    async def auth_error_handler(request: Request, exc: AuthenticationError) -> JSONResponse:
        return JSONResponse(status_code=401, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(AuthorizationError)
    async def authz_error_handler(request: Request, exc: AuthorizationError) -> JSONResponse:
        return JSONResponse(status_code=403, content={"error": exc.message, "code": exc.code})

    @app.exception_handler(ClinicFlowError)
    async def generic_clinicflow_error_handler(
        request: Request, exc: ClinicFlowError
    ) -> JSONResponse:
        """Catch-all for any ClinicFlowError not handled above."""
        log.error("unhandled_domain_error", error=exc.message, code=exc.code)
        return JSONResponse(status_code=500, content={"error": exc.message, "code": exc.code})

    # ── Routers ───────────────────────────────────────────────────────────────
    # Phase 0: Health only
    # Phase 1: auth
    app.include_router(health.router)
    app.include_router(auth_router.router)

    # Root redirect
    @app.get("/", include_in_schema=False)
    async def root() -> dict[str, str]:
        return {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "docs": "/docs",
            "health": "/health/liveness",
        }

    return app


# ── Application Instance ──────────────────────────────────────────────────────
# uvicorn app.main:app
app = create_app()
