"""
ClinicFlow — SQLAlchemy Model Base

All models inherit from Base.
All models also use TimestampMixin which adds created_at and updated_at.

The updated_at column uses onupdate=func.now() which automatically updates
the timestamp whenever a row is updated — no application code needed.
"""

from datetime import datetime

from sqlalchemy import DateTime, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """
    SQLAlchemy declarative base.
    All ClinicFlow models inherit from this.

    SQLAlchemy 2.0 style:
        - Use Mapped[type] for column type annotations
        - Use mapped_column() for column configuration
        - Relationships use Mapped[list[...]] or Mapped[...]
    """

    pass


class TimestampMixin:
    """
    Adds created_at and updated_at to any model.

    created_at: set once when row is inserted, never changes
    updated_at: set on insert AND updated automatically on every update

    Usage:
        class Appointment(Base, TimestampMixin):
            __tablename__ = "appointments"
            id: Mapped[int] = mapped_column(primary_key=True)
            # created_at and updated_at are added automatically
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # Set by DB on INSERT
        nullable=False,
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),  # Set by DB on INSERT
        onupdate=func.now(),  # Updated by DB on every UPDATE
        nullable=False,
    )
