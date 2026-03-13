"""ClinicFlow — Patient and Service Models"""

import datetime

from sqlalchemy import Boolean, Date, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Patient(Base, TimestampMixin):
    """
    Extended patient profile. Linked optionally to a user account.

    user_id is NULLABLE — supports guest booking (no account required).
    A guest patient is identified by phone number.
    If they later register, user_id is backfilled.

    total_visits and last_visit_date are denormalised counters updated
    when an appointment is marked 'completed'. This avoids counting
    appointments on every patient list query.
    """

    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id"), unique=True, nullable=True, index=True
    )
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    phone: Mapped[str] = mapped_column(String(15), nullable=False, index=True)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    date_of_birth: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)
    gender: Mapped[str | None] = mapped_column(String(20), nullable=True)
    blood_group: Mapped[str | None] = mapped_column(String(5), nullable=True)
    known_allergies: Mapped[str | None] = mapped_column(Text, nullable=True)
    emergency_contact_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    preferred_language: Mapped[str] = mapped_column(
        String(20), nullable=False, default="en", server_default="en"
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)  # staff-visible notes
    total_visits: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    last_visit_date: Mapped[datetime.date | None] = mapped_column(Date, nullable=True)

    # Relationships
    user: Mapped["User | None"] = relationship("User", back_populates="patient")  # type: ignore[name-defined]  # noqa: F821
    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment", back_populates="patient"
    )  # type: ignore[name-defined]  # noqa: F821

    def __repr__(self) -> str:
        return f"<Patient id={self.id} name={self.full_name} phone={self.phone}>"


class Service(Base, TimestampMixin):
    """
    Clinic service catalogue.
    Each appointment is linked to a service type.

    Examples:
      - New Consultation (30 min, ₹500)
      - Follow-up Visit (15 min, ₹300)
      - ECG (20 min, ₹800)
      - Health Checkup (60 min, ₹2000)
    """

    __tablename__ = "services"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    clinic_id: Mapped[int] = mapped_column(ForeignKey("clinics.id"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    fee: Mapped[float] = mapped_column(Numeric(8, 2), nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Relationship
    clinic: Mapped["Clinic"] = relationship("Clinic", back_populates="services")  # type: ignore[name-defined]  # noqa: F821
    appointments: Mapped[list["Appointment"]] = relationship(
        "Appointment", back_populates="service"
    )  # type: ignore[name-defined]  # noqa: F821

    def __repr__(self) -> str:
        return f"<Service id={self.id} name={self.name} fee={self.fee}>"
