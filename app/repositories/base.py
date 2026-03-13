"""
ClinicFlow — Base Repository

The Repository pattern keeps all database queries in one place.
Routes call services. Services call repositories. Repositories talk to the DB.

WHY THE REPOSITORY PATTERN?
  - Routes stay thin (no SQL scattered in route handlers)
  - Services stay testable (mock the repository, test the logic)
  - DB queries are reusable (one get_by_id() used everywhere)
  - Easy to switch DB libraries later (unlikely, but architecturally clean)

GENERIC TYPE:
  BaseRepository[User] gives us a repository typed for User.
  self.get_by_id(5) returns User | None (not Any).
  The type checker knows the return type without us repeating it.
"""

from typing import Any, Generic, TypeVar

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.base import Base

# T is the SQLAlchemy model type this repository works with
T = TypeVar("T", bound=Base)


class BaseRepository(Generic[T]):
    """
    Generic async repository with common CRUD operations.
    Subclass for each model and add model-specific queries there.

    Usage:
        class UserRepository(BaseRepository[User]):
            def __init__(self, db: AsyncSession):
                super().__init__(db, User)

            async def get_by_email(self, email: str) -> User | None:
                result = await self.db.execute(
                    select(User).where(User.email == email)
                )
                return result.scalar_one_or_none()
    """

    def __init__(self, db: AsyncSession, model: type[T]) -> None:
        self.db = db
        self.model = model

    async def get_by_id(self, record_id: int) -> T | None:
        """Fetch a single record by primary key. Returns None if not found."""
        result = await self.db.execute(
            select(self.model).where(self.model.id == record_id)  # type: ignore[attr-defined]
        )
        return result.scalar_one_or_none()

    async def get_all(self, *, limit: int = 100, offset: int = 0) -> list[T]:
        """Fetch all records with pagination. Always paginate — never SELECT * without limit."""
        result = await self.db.execute(select(self.model).limit(limit).offset(offset))
        return list(result.scalars().all())

    async def create(self, **kwargs: Any) -> T:
        """
        Create a new record from keyword arguments.

        Usage:
            user = await repo.create(email="a@b.com", full_name="Alice", ...)
        """
        instance = self.model(**kwargs)
        self.db.add(instance)
        await self.db.flush()  # Flush assigns the DB-generated id without committing
        await self.db.refresh(instance)  # Reload to get server_default values
        return instance

    async def update(self, instance: T, **kwargs: Any) -> T:
        """
        Update fields on an existing record.

        Usage:
            user = await repo.update(user, full_name="New Name", phone="9876543210")
        """
        for key, value in kwargs.items():
            setattr(instance, key, value)
        await self.db.flush()
        await self.db.refresh(instance)
        return instance

    async def delete(self, instance: T) -> None:
        """
        Hard delete a record.
        Prefer soft delete (is_active=False) for most entities.
        Use this only for truly disposable records (e.g., schedule overrides).
        """
        await self.db.delete(instance)
        await self.db.flush()

    async def count(self) -> int:
        """Count total records in the table."""
        from sqlalchemy import func, select

        result = await self.db.execute(select(func.count()).select_from(self.model))
        return result.scalar_one()
