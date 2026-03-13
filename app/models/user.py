"""ClinicFlow — User Model"""

import enum
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class UserRole(str, enum.Enum):
    """
    User roles — determines what parts of the system a user can access.

    patient  → can book appointments, see own history
    doctor   → can see schedule, update appointment status, add notes
    staff    → same as doctor (receptionist access)
    admin    → full access including clinic config and analytics
    """

    PATIENT = "patient"
    DOCTOR = "doctor"
    STAFF = "staff"
    ADMIN = "admin"


class User(Base, TimestampMixin):
    """
    All human users of the system.
    Role determines portal access (patient portal vs staff dashboard).

    Design note: We use a single users table for all roles rather than
    separate patient/staff tables at the user level. The patients table
    extends users for patient-specific fields. Doctors link via doctors.user_id.
    This simplifies auth — one login flow, role in JWT claims.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    phone: Mapped[str | None] = mapped_column(String(15), unique=True, nullable=True, index=True)
    hashed_password: Mapped[str | None] = mapped_column(
        String, nullable=True
    )  # nullable for OTP-only login
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="userrole", values_callable=lambda x: [e.value for e in x]),
        nullable=False,
        default=UserRole.PATIENT,
        server_default=UserRole.PATIENT.value,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )
    email_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relationships (populated when needed — not loaded by default)
    patient: Mapped["Patient | None"] = relationship(
        "Patient", back_populates="user", uselist=False
    )  # type: ignore[name-defined]  # noqa: F821
    doctor: Mapped["Doctor | None"] = relationship("Doctor", back_populates="user", uselist=False)  # type: ignore[name-defined]  # noqa: F821

    def __repr__(self) -> str:
        return f"<User id={self.id} email={self.email} role={self.role}>"

    @property
    def is_staff(self) -> bool:
        """True for doctor, staff, or admin roles."""
        return self.role in (UserRole.DOCTOR, UserRole.STAFF, UserRole.ADMIN)

    @property
    def is_admin(self) -> bool:
        return self.role == UserRole.ADMIN
