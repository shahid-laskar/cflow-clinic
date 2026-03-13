"""ClinicFlow — Clinic Model"""

from sqlalchemy import Boolean, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class Clinic(Base, TimestampMixin):
    """
    Clinic profile and configuration.
    One record per deployment (single-clinic system, extensible to multi-clinic).

    The slug is used in URLs: /city-care/book → shows City Care Clinic booking page.
    """

    __tablename__ = "clinics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    slug: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    address_line1: Mapped[str] = mapped_column(String(200), nullable=False)
    address_line2: Mapped[str | None] = mapped_column(String(200), nullable=True)
    city: Mapped[str] = mapped_column(String(50), nullable=False)
    state: Mapped[str] = mapped_column(String(50), nullable=False)
    pincode: Mapped[str] = mapped_column(String(6), nullable=False)
    phone: Mapped[str] = mapped_column(String(15), nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    logo_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    timezone: Mapped[str] = mapped_column(
        String(50), nullable=False, default="Asia/Kolkata", server_default="Asia/Kolkata"
    )
    booking_advance_days: Mapped[int] = mapped_column(
        Integer, nullable=False, default=30, server_default="30"
    )
    cancellation_hours: Mapped[int] = mapped_column(
        Integer, nullable=False, default=2, server_default="2"
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default="true"
    )

    # Relationships
    doctors: Mapped[list["Doctor"]] = relationship("Doctor", back_populates="clinic")  # type: ignore[name-defined]  # noqa: F821
    services: Mapped[list["Service"]] = relationship("Service", back_populates="clinic")  # type: ignore[name-defined]  # noqa: F821

    def __repr__(self) -> str:
        return f"<Clinic id={self.id} name={self.name} slug={self.slug}>"
