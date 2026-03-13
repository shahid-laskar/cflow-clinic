"""
ClinicFlow — Structured Logging

Uses structlog for structured JSON logs in production,
and pretty coloured logs in development.

Every log entry automatically includes:
  - timestamp
  - log level
  - request_id (if in request context)
  - event (the message)
  - any extra key=value pairs you pass

Usage:
    from app.core.logging import get_logger
    log = get_logger(__name__)

    log.info("appointment_created", booking_ref="CF-2026-000001", doctor_id=5)
    log.warning("slot_conflict_detected", doctor_id=5, slot="10:30")
    log.error("email_send_failed", appointment_id=42, error=str(e))
"""

import logging
import sys

import structlog

from app.core.config import settings


def configure_logging() -> None:
    """
    Set up structlog. Called once at application startup.
    - Development: pretty, coloured output for readability
    - Production: JSON output for log aggregators (Datadog, CloudWatch, etc.)
    """
    # Configure stdlib logging (uvicorn uses this)
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    )

    # Shared processors applied to every log entry
    shared_processors: list = [
        structlog.contextvars.merge_contextvars,  # Adds request_id etc from context
        # structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.PositionalArgumentsFormatter(),
        structlog.processors.StackInfoRenderer(),
        structlog.processors.UnicodeDecoder(),
    ]

    if settings.is_development:
        # Pretty coloured output for development
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(colors=True),
        ]
    else:
        # JSON output for production — parseable by log aggregators
        processors = shared_processors + [
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]

    structlog.configure(
        processors=processors,
        wrapper_class=structlog.make_filtering_bound_logger(
            getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
        ),
        context_class=dict,
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> structlog.BoundLogger:
    """
    Get a logger for a module.

    Example:
        log = get_logger(__name__)
        log.info("server_started", port=8000)
    """
    return structlog.get_logger(name)
