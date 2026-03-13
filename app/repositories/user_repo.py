"""
ClinicFlow — User Repository

All database queries for the users table live here.
No SQL anywhere else for User operations.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    def __init__(self, db: AsyncSession) -> None:
        super().__init__(db, User)

    async def get_by_email(self, email: str) -> User | None:
        """
        Fetch user by email address (case-insensitive).
        Used in: login, registration duplicate check.
        """
        result = await self.db.execute(select(User).where(User.email == email.lower().strip()))
        return result.scalar_one_or_none()

    async def get_by_phone(self, phone: str) -> User | None:
        """
        Fetch user by phone number.
        Used in: registration duplicate check, patient lookup.
        """
        result = await self.db.execute(select(User).where(User.phone == phone))
        return result.scalar_one_or_none()

    async def email_exists(self, email: str) -> bool:
        """Quick check if email is already registered. Avoids loading full user object."""
        result = await self.db.execute(select(User.id).where(User.email == email.lower().strip()))
        return result.scalar_one_or_none() is not None

    async def phone_exists(self, phone: str) -> bool:
        """Quick check if phone is already registered."""
        result = await self.db.execute(select(User.id).where(User.phone == phone))
        return result.scalar_one_or_none() is not None

    async def create_user(
        self,
        email: str,
        full_name: str,
        hashed_password: str,
        role: UserRole = UserRole.PATIENT,
        phone: str | None = None,
    ) -> User:
        """
        Create a new user record.
        Password must be hashed BEFORE calling this — never pass plain text here.
        """
        return await self.create(
            email=email.lower().strip(),
            full_name=full_name.strip(),
            hashed_password=hashed_password,
            role=role,
            phone=phone,
            is_active=True,
            email_verified=False,
        )

    async def update_last_login(self, user: User) -> User:
        """Record the time of successful login. Used for security auditing."""
        return await self.update(user, last_login_at=datetime.now(UTC))

    async def deactivate(self, user: User) -> User:
        """Soft-delete: set is_active=False. User cannot log in but record is preserved."""
        return await self.update(user, is_active=False)

    async def list_by_role(
        self, role: UserRole, *, limit: int = 100, offset: int = 0
    ) -> list[User]:
        """List all users with a given role. Used in admin staff management."""
        result = await self.db.execute(
            select(User)
            .where(User.role == role)
            .order_by(User.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(result.scalars().all())
