"""
ClinicFlow — FastAPI Dependency Injection

These functions are used as FastAPI dependencies via Depends().
They run before every protected route handler.

HOW FASTAPI DEPENDENCIES WORK:
  @router.get("/me")
  async def get_me(current_user: User = Depends(get_current_user)):
      return current_user

  FastAPI calls get_current_user() automatically, passes the result
  as current_user. If get_current_user() raises an exception, the
  route handler never runs — FastAPI returns the error response.

DEPENDENCY CHAIN:
  get_current_user
    └── reads Authorization header
    └── calls decode_access_token()         (raises 401 if bad token)
    └── queries DB for user by id           (raises 401 if not found)
    └── checks user.is_active               (raises 401 if deactivated)
    └── returns User object

  require_role("admin")
    └── calls get_current_user              (inherits all checks above)
    └── checks user.role == "admin"         (raises 403 if wrong role)

TYPE ALIASES (for cleaner route signatures):
  Instead of:  current_user: Annotated[User, Depends(get_current_user)]
  We write:    current_user: CurrentUser
"""

from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import decode_access_token, get_user_id_from_token
from app.models.user import User, UserRole

# HTTPBearer extracts the token from: Authorization: Bearer <token>
# auto_error=False means we handle the error ourselves (better error messages)
_bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    db: Annotated[AsyncSession, Depends(get_async_db)],
) -> User:
    """
    Core auth dependency. Validates JWT and returns the User from the DB.

    Steps:
      1. Extract token from Authorization: Bearer <token> header
      2. Decode + validate the JWT (signature, expiry, type)
      3. Extract user_id from token payload
      4. Load User from database (verifies user still exists)
      5. Check user.is_active (deactivated accounts are blocked)
      6. Return the User object

    Raises AuthenticationError (→ 401) for any failure.
    """
    if not credentials:
        raise AuthenticationError("Authorization header missing. Use: Bearer <token>")

    payload = decode_access_token(credentials.credentials)
    user_id = get_user_id_from_token(payload)

    # Load user from DB — confirms they still exist and is_active
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise AuthenticationError("User account not found")

    if not user.is_active:
        raise AuthenticationError("User account has been deactivated")

    return user


def require_role(*roles: UserRole):
    """
    Dependency factory that requires the current user to have one of the given roles.

    Usage:
        # Only admin
        @router.get("/admin/stats")
        async def admin_stats(user: User = Depends(require_role(UserRole.ADMIN))):
            ...

        # Doctor or admin
        @router.patch("/appointments/{id}/status")
        async def update_status(
            user: User = Depends(require_role(UserRole.DOCTOR, UserRole.STAFF, UserRole.ADMIN))
        ):
            ...

    Raises AuthorizationError (→ 403) if role doesn't match.
    """

    async def _check_role(
        current_user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if current_user.role not in roles:
            allowed = ", ".join(r.value for r in roles)
            raise AuthorizationError(
                f"This action requires role: {allowed}. Your role is: {current_user.role.value}"
            )
        return current_user

    return _check_role


# ── Type Aliases ──────────────────────────────────────────────────────────────
# Use these in route signatures for cleaner code.
#
# Instead of:
#   async def route(user: Annotated[User, Depends(get_current_user)]):
# Write:
#   async def route(user: CurrentUser):

CurrentUser = Annotated[User, Depends(get_current_user)]
AdminUser = Annotated[User, Depends(require_role(UserRole.ADMIN))]
StaffUser = Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.STAFF, UserRole.ADMIN))]
DoctorUser = Annotated[User, Depends(require_role(UserRole.DOCTOR, UserRole.ADMIN))]
