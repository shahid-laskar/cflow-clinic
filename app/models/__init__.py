"""
ClinicFlow — Models Package

Import all models here so Alembic can discover them when generating migrations.
Alembic inspects Base.metadata to find all table definitions — if a model
isn't imported here, Alembic won't know about it and won't create its table.

Rule: Every new model file MUST be imported here.
"""

from app.models.appointment import (
    VALID_TRANSITIONS,
    Appointment,
    AppointmentNote,
    AppointmentStatus,
    AppointmentType,
    AuditLog,
    Reminder,
    is_valid_transition,
)
from app.models.base import Base, TimestampMixin
from app.models.clinic import Clinic
from app.models.doctor import Doctor, DoctorSchedule, ScheduleOverride
from app.models.patient import Patient, Service
from app.models.user import User, UserRole

__all__ = [
    # Base
    "Base",
    "TimestampMixin",
    # Users
    "User",
    "UserRole",
    # Clinic
    "Clinic",
    # Doctors
    "Doctor",
    "DoctorSchedule",
    "ScheduleOverride",
    # Patients & Services
    "Patient",
    "Service",
    # Appointments
    "Appointment",
    "AppointmentNote",
    "AppointmentStatus",
    "AppointmentType",
    "AuditLog",
    "Reminder",
    "VALID_TRANSITIONS",
    "is_valid_transition",
]
