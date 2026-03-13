"""
ClinicFlow — Custom Exceptions

All business logic errors are raised as these exceptions.
The global exception handler in main.py converts them to JSON HTTP responses.

Why custom exceptions instead of raising HTTPException directly?
  - Services and repositories don't know about HTTP — they raise domain errors
  - Routers catch domain errors and convert to HTTP responses
  - Testable without an HTTP client
  - Error codes are consistent and documentable

Usage in a service:
    from app.core.exceptions import NotFoundError, ConflictError

    def get_doctor(doctor_id: int) -> Doctor:
        doctor = repo.get_by_id(doctor_id)
        if not doctor:
            raise NotFoundError("Doctor", doctor_id)
        return doctor

Usage in a router (automatic via exception handler — no try/catch needed):
    @router.get("/doctors/{doctor_id}")
    async def get_doctor(doctor_id: int):
        return doctor_service.get_doctor(doctor_id)
        # NotFoundError automatically becomes 404 JSON response
"""

from typing import Any


class ClinicFlowError(Exception):
    """Base exception for all ClinicFlow business errors."""

    def __init__(self, message: str, code: str = "INTERNAL_ERROR") -> None:
        self.message = message
        self.code = code
        super().__init__(message)


class NotFoundError(ClinicFlowError):
    """Resource does not exist. → 404 Not Found"""

    def __init__(self, resource: str, identifier: Any = None) -> None:
        id_part = f" with id={identifier}" if identifier is not None else ""
        super().__init__(
            message=f"{resource}{id_part} not found",
            code="NOT_FOUND",
        )
        self.resource = resource
        self.identifier = identifier


class ConflictError(ClinicFlowError):
    """Resource already exists or state conflict. → 409 Conflict"""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="CONFLICT")


class ValidationError(ClinicFlowError):
    """Business rule validation failed. → 422 Unprocessable Entity"""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message=message, code="VALIDATION_ERROR")
        self.field = field


class AuthenticationError(ClinicFlowError):
    """Invalid credentials or expired token. → 401 Unauthorized"""

    def __init__(self, message: str = "Invalid credentials") -> None:
        super().__init__(message=message, code="AUTHENTICATION_FAILED")


class AuthorizationError(ClinicFlowError):
    """Authenticated but not permitted. → 403 Forbidden"""

    def __init__(self, message: str = "You do not have permission to perform this action") -> None:
        super().__init__(message=message, code="FORBIDDEN")


class SlotUnavailableError(ClinicFlowError):
    """
    The requested appointment slot is no longer available.
    This is the concurrency error — someone else booked it first.
    → 409 Conflict
    """

    def __init__(self, start_time: str) -> None:
        super().__init__(
            message=f"The slot at {start_time} is no longer available. Please choose another slot.",
            code="SLOT_UNAVAILABLE",
        )
        self.start_time = start_time


class BookingPolicyError(ClinicFlowError):
    """
    Booking violates clinic policy.
    Examples: booking too far in advance, cancelling too close to appointment time.
    → 422 Unprocessable Entity
    """

    def __init__(self, message: str) -> None:
        super().__init__(message=message, code="BOOKING_POLICY_VIOLATION")


class InvalidStateTransitionError(ClinicFlowError):
    """
    Appointment status transition is not allowed by the state machine.
    → 422 Unprocessable Entity
    """

    def __init__(self, current: str, requested: str) -> None:
        super().__init__(
            message=f"Cannot transition appointment from '{current}' to '{requested}'",
            code="INVALID_STATE_TRANSITION",
        )
        self.current = current
        self.requested = requested


class RateLimitError(ClinicFlowError):
    """Too many requests. → 429 Too Many Requests"""

    def __init__(self, message: str = "Too many requests. Please try again later.") -> None:
        super().__init__(message=message, code="RATE_LIMIT_EXCEEDED")
