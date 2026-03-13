"""
Phase 0 Verification Tests
===========================
These tests verify the scaffold is correct WITHOUT requiring a database.
They import your modules and check the structure is sound.

Run with: python -m pytest tests/test_phase0.py -v

ALL of these should pass before moving to Phase 1.
If any fail, the scaffold has an error that must be fixed first.
"""

from pathlib import Path


# ── Test 1: All core modules import without errors ────────────────────────────
class TestImports:
    def test_config_imports(self):
        """Settings class must be importable and have required fields."""
        from app.core.config import settings

        assert settings.APP_NAME == "ClinicFlow"
        assert settings.APP_VERSION == "1.0.0"
        assert isinstance(settings.CORS_ORIGINS, list)

    def test_database_imports(self):
        """Database module must export both engines and session factories."""
        from app.core.database import (
            async_engine,
            sync_engine,
        )

        assert async_engine is not None
        assert sync_engine is not None

    def test_exceptions_import(self):
        """All custom exceptions must be importable."""
        from app.core.exceptions import (
            ClinicFlowError,
            ConflictError,
            NotFoundError,
            SlotUnavailableError,
        )

        # Verify they're all proper exception classes
        assert issubclass(NotFoundError, ClinicFlowError)
        assert issubclass(ConflictError, ClinicFlowError)
        assert issubclass(SlotUnavailableError, ClinicFlowError)

    def test_models_import(self):
        """All models must be importable via the __init__.py."""
        from app.models import (
            Appointment,
            Base,
            User,
        )

        assert Base is not None
        assert User is not None
        assert Appointment is not None

    def test_main_app_imports(self):
        """FastAPI app must be importable."""
        from app.main import app

        assert app is not None


# ── Test 2: Configuration correctness ─────────────────────────────────────────
class TestConfiguration:
    def test_settings_have_required_fields(self):
        from app.core.config import settings

        required = [
            "APP_NAME",
            "SECRET_KEY",
            "DATABASE_URL",
            "DATABASE_URL_SYNC",
            "REDIS_URL",
            "JWT_ALGORITHM",
            "ACCESS_TOKEN_EXPIRE_MINUTES",
            "SMTP_HOST",
            "SMTP_PORT",
            "CLINIC_TIMEZONE",
        ]
        for field in required:
            assert hasattr(settings, field), f"Settings missing field: {field}"

    def test_secret_key_minimum_length(self):
        from app.core.config import settings

        assert len(settings.SECRET_KEY) >= 32, (
            f"SECRET_KEY is too short ({len(settings.SECRET_KEY)} chars). "
            "Must be at least 32 characters."
        )

    def test_database_url_uses_asyncpg(self):
        from app.core.config import settings

        assert "asyncpg" in settings.DATABASE_URL, (
            "DATABASE_URL must use asyncpg driver for async FastAPI routes"
        )

    def test_database_url_sync_uses_psycopg2(self):
        from app.core.config import settings

        assert "psycopg2" in settings.DATABASE_URL_SYNC, (
            "DATABASE_URL_SYNC must use psycopg2 for Alembic and Celery"
        )

    def test_cors_origins_is_list(self):
        from app.core.config import settings

        assert isinstance(settings.CORS_ORIGINS, list)
        assert len(settings.CORS_ORIGINS) > 0


# ── Test 3: Model structure ────────────────────────────────────────────────────
class TestModelStructure:
    def test_all_models_in_base_metadata(self):
        """
        Every model that inherits from Base must appear in Base.metadata.
        If a model is missing here, Alembic won't create its table.
        """
        # Import models to populate metadata
        import app.models  # noqa: F401
        from app.models import Base

        table_names = set(Base.metadata.tables.keys())
        expected_tables = {
            "users",
            "clinics",
            "doctors",
            "doctor_schedules",
            "schedule_overrides",
            "patients",
            "services",
            "appointments",
            "appointment_notes",
            "reminders",
            "audit_logs",
        }
        missing = expected_tables - table_names
        assert not missing, (
            f"These tables are missing from Base.metadata: {missing}\n"
            "Check that all models are imported in app/models/__init__.py"
        )

    def test_appointment_has_booking_ref(self):
        from app.models import Appointment

        columns = {c.name for c in Appointment.__table__.columns}
        assert "booking_ref" in columns
        assert "start_utc" in columns
        assert "patient_name" in columns  # denormalised snapshot

    def test_appointment_status_enum_values(self):
        from app.models import AppointmentStatus

        expected = {
            "pending",
            "confirmed",
            "in_progress",
            "completed",
            "cancelled",
            "no_show",
            "rescheduled",
        }
        actual = {s.value for s in AppointmentStatus}
        assert actual == expected

    def test_valid_transitions_covers_all_statuses(self):
        from app.models import VALID_TRANSITIONS, AppointmentStatus

        for status in AppointmentStatus:
            assert status in VALID_TRANSITIONS, (
                f"AppointmentStatus.{status.name} has no entry in VALID_TRANSITIONS"
            )

    def test_terminal_states_have_no_transitions(self):
        from app.models import VALID_TRANSITIONS, AppointmentStatus

        terminal = {
            AppointmentStatus.COMPLETED,
            AppointmentStatus.CANCELLED,
            AppointmentStatus.NO_SHOW,
            AppointmentStatus.RESCHEDULED,
        }
        for status in terminal:
            assert VALID_TRANSITIONS[status] == [], (
                f"{status} should be a terminal state with no allowed transitions"
            )

    def test_is_valid_transition_function(self):
        from app.models import AppointmentStatus, is_valid_transition

        # Valid transitions
        assert is_valid_transition(AppointmentStatus.CONFIRMED, AppointmentStatus.IN_PROGRESS)
        assert is_valid_transition(AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED)
        assert is_valid_transition(AppointmentStatus.IN_PROGRESS, AppointmentStatus.COMPLETED)
        # Invalid transitions
        assert not is_valid_transition(AppointmentStatus.COMPLETED, AppointmentStatus.CONFIRMED)
        assert not is_valid_transition(AppointmentStatus.CANCELLED, AppointmentStatus.CONFIRMED)
        assert not is_valid_transition(AppointmentStatus.IN_PROGRESS, AppointmentStatus.PENDING)

    def test_doctor_schedule_has_unique_constraint(self):
        from app.models.doctor import DoctorSchedule

        constraint_names = {c.name for c in DoctorSchedule.__table__.constraints}
        assert "uq_doctor_schedule" in constraint_names

    def test_user_role_enum(self):
        from app.models import UserRole

        roles = {r.value for r in UserRole}
        assert "patient" in roles
        assert "doctor" in roles
        assert "staff" in roles
        assert "admin" in roles


# ── Test 4: Exception behaviour ────────────────────────────────────────────────
class TestExceptions:
    def test_not_found_error_message(self):
        from app.core.exceptions import NotFoundError

        err = NotFoundError("Doctor", 42)
        assert "Doctor" in err.message
        assert "42" in err.message
        assert err.code == "NOT_FOUND"

    def test_slot_unavailable_error(self):
        from app.core.exceptions import SlotUnavailableError

        err = SlotUnavailableError("10:30")
        assert "10:30" in err.message
        assert err.code == "SLOT_UNAVAILABLE"

    def test_invalid_state_transition_error(self):
        from app.core.exceptions import InvalidStateTransitionError

        err = InvalidStateTransitionError("completed", "confirmed")
        assert "completed" in err.message
        assert "confirmed" in err.message

    def test_all_errors_inherit_from_base(self):
        from app.core.exceptions import (
            AuthenticationError,
            AuthorizationError,
            ClinicFlowError,
            ConflictError,
            NotFoundError,
        )

        for exc_class in [NotFoundError, ConflictError, AuthenticationError, AuthorizationError]:
            assert issubclass(exc_class, ClinicFlowError)
            assert issubclass(exc_class, Exception)


# ── Test 5: FastAPI app structure ─────────────────────────────────────────────
class TestAppStructure:
    def test_app_has_health_routes(self):
        from app.main import app

        routes = {route.path for route in app.routes}
        assert "/health/liveness" in routes
        assert "/health/readiness" in routes

    def test_app_title_and_version(self):
        from app.core.config import settings
        from app.main import app

        assert app.title == settings.APP_NAME
        assert app.version == settings.APP_VERSION

    def test_docs_available_in_dev(self):
        from app.core.config import settings
        from app.main import app

        if settings.is_development:
            assert app.docs_url == "/docs"
        else:
            assert app.docs_url is None


# ── Test 6: Project file structure ─────────────────────────────────────────────
class TestProjectStructure:
    """Verify all required files exist."""

    base = Path(__file__).parent.parent

    def _check(self, *parts: str) -> None:
        path = self.base.joinpath(*parts)
        assert path.exists(), f"Required file missing: {path}"

    def test_core_files_exist(self):
        for f in [
            "app/core/config.py",
            "app/core/database.py",
            "app/core/logging.py",
            "app/core/exceptions.py",
        ]:
            self._check(f)

    def test_model_files_exist(self):
        for f in [
            "app/models/__init__.py",
            "app/models/base.py",
            "app/models/user.py",
            "app/models/clinic.py",
            "app/models/doctor.py",
            "app/models/patient.py",
            "app/models/appointment.py",
        ]:
            self._check(f)

    def test_config_files_exist(self):
        for f in [
            ".env",
            "alembic.ini",
            "alembic/env.py",
            "Makefile",
            "pyproject.toml",
            "docker-compose.yml",
        ]:
            self._check(f)

    def test_docker_files_exist(self):
        self._check("docker", "Dockerfile")
