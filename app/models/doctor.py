"""ClinicFlow — Doctor, DoctorSchedule, ScheduleOverride Models"""

import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Doctor(Base, TimestampMixin):
    """
    Doctor profile linked to a user account.

    slot_duration_minutes: How long each appointment slot is.
      15 min → 4 patients/hour → 9am-1pm = 16 patients
      20 min → 3 patients/hour → 9am-1pm = 12 patients

    max_patients_per_slot: Usually 1. Setting >1 enables token-queue
      mode (common in India where multiple patients share a time slot
      and wait to be called by token number).
    """

    __tablename__ = "doctors"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinics.id"), nullable=False)
    title: Mapped[str] = mapped_column(
        String(20), nullable=False, default="Dr.", server_default="Dr."
    )
    specialization: Mapped[str] = mapped_column(String(100), nullable=False)
    qualifications: Mapped[list] = mapped_column(ARRAY(String), nullable=False, server_default="{}")
    experience_years: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    bio: Mapped[str | None] = mapped_column(Text, nullable=True)
    profile_photo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    consultation_fee: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    followup_fee: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    slot_duration_minutes: Mapped[int] = mapped_column(
        Integer, nullable=False, default=15, server_default="15"
    )
    max_patients_per_slot: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    is_available: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Relationships
    user: Mapped["User"] = relationship("User", back_populates="doctor")  # type: ignore[name-defined]  # noqa: F821
    clinic: Mapped["Clinic"] = relationship("Clinic", back_populates="doctors")  # type: ignore[name-defined]  # noqa: F821
    schedules: Mapped[list["DoctorSchedule"]] = relationship(
        "DoctorSchedule", back_populates="doctor", cascade="all, delete-orphan"
    )
    overrides: Mapped[list["ScheduleOverride"]] = relationship(
        "ScheduleOverride", back_populates="doctor", cascade="all, delete-orphan"
    )
    appointments: Mapped[list["Appointment"]] = relationship("Appointment", back_populates="doctor")  # type: ignore[name-defined]  # noqa: F821

    def __repr__(self) -> str:
        return f"<Doctor id={self.id} name={self.title} specialization={self.specialization}>"


class DoctorSchedule(Base, TimestampMixin):
    """
    Weekly recurring availability template.

    If a doctor works Mon–Fri 9am–1pm and 4pm–7pm, that's:
      10 rows: 2 rows per day (morning + evening) × 5 days

    day_of_week: 0=Monday, 1=Tuesday, ..., 6=Sunday

    start_time / end_time stored as TIME (no timezone).
    The clinic's timezone is applied at query time.

    The (doctor_id, day_of_week, start_time) unique constraint prevents
    duplicate schedule entries for the same doctor/day/time.
    """

    __tablename__ = "doctor_schedules"
    __table_args__ = (
        UniqueConstraint("doctor_id", "day_of_week", "start_time", name="uq_doctor_schedule"),
        CheckConstraint("end_time > start_time", name="ck_schedule_valid_times"),
        CheckConstraint("day_of_week BETWEEN 0 AND 6", name="ck_schedule_valid_day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"), nullable=False, index=True)
    day_of_week: Mapped[int] = mapped_column(SmallInteger, nullable=False)  # 0=Mon, 6=Sun
    start_time: Mapped[datetime.time] = mapped_column(Time, nullable=False)  # e.g., 09:00:00
    end_time: Mapped[datetime.time] = mapped_column(Time, nullable=False)  # e.g., 13:00:00
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Relationship
    doctor: Mapped["Doctor"] = relationship("Doctor", back_populates="schedules")

    def __repr__(self) -> str:
        days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        day = days[self.day_of_week] if 0 <= self.day_of_week <= 6 else "?"
        return (
            f"<DoctorSchedule doctor_id={self.doctor_id} {day} {self.start_time}–{self.end_time}>"
        )


class ScheduleOverride(Base):
    """
    Day-specific exceptions to the weekly schedule.

    Use cases:
      - Doctor on holiday: is_closed=True, no start/end times
      - Changed hours for one day: is_closed=False, with custom start/end
      - Extra morning slot added for one day: is_closed=False, with times

    Note: No TimestampMixin on updated_at — overrides are created and deleted,
    not updated. We keep created_at for audit trail.
    """

    __tablename__ = "schedule_overrides"
    __table_args__ = (
        UniqueConstraint("doctor_id", "override_date", "start_time", name="uq_override"),
        CheckConstraint(
            "(is_closed = true) OR (start_time IS NOT NULL AND end_time IS NOT NULL AND end_time > start_time)",
            name="ck_override_valid",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    doctor_id: Mapped[int] = mapped_column(ForeignKey("doctors.id"), nullable=False, index=True)
    override_date: Mapped[datetime.date] = mapped_column(Date, nullable=False, index=True)
    is_closed: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    start_time: Mapped[datetime.time | None] = mapped_column(Time, nullable=True)
    end_time: Mapped[datetime.time | None] = mapped_column(Time, nullable=True)
    reason: Mapped[str | None] = mapped_column(String(200), nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(
        __import__("sqlalchemy", fromlist=["DateTime"]).DateTime(timezone=True),
        server_default=__import__("sqlalchemy", fromlist=["func"]).func.now(),
        nullable=False,
    )

    # Relationship
    doctor: Mapped["Doctor"] = relationship("Doctor", back_populates="overrides")

    def __repr__(self) -> str:
        status = "CLOSED" if self.is_closed else f"{self.start_time}–{self.end_time}"
        return f"<ScheduleOverride doctor_id={self.doctor_id} date={self.override_date} {status}>"
