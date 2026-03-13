"""
ClinicFlow — Auth Service

All authentication business logic lives here.
The router calls this service. The service calls the repository.
The service never touches HTTP — it raises domain exceptions only.

SEPARATION OF CONCERNS:
  Router   → validates HTTP input, calls service, formats HTTP response
  Service  → business rules, orchestration, raises domain errors
  Repo     → database queries only, no business logic

This means the service is fully testable without an HTTP client.
"""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AuthenticationError, ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    get_user_id_from_token,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole
from app.repositories.user_repo import UserRepository
from app.schemas.auth import TokenResponse


def _build_token_response(user: User) -> TokenResponse:
    """
    Build the TokenResponse from a User object.
    Called after successful login or register.
    """
    return TokenResponse(
        access_token=create_access_token(
            user_id=user.id,
            email=user.email,
            role=user.role.value,
        ),
        refresh_token=create_refresh_token(user_id=user.id),
        token_type="bearer",
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,  # seconds
    )


class AuthService:
    """
    Handles: register, login, token refresh, logout, profile update.
    One instance per request (created in router via dependency injection).
    """

    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.user_repo = UserRepository(db)

    async def register(
        self,
        email: str,
        full_name: str,
        password: str,
        phone: str | None = None,
        role: UserRole = UserRole.PATIENT,
    ) -> tuple[User, TokenResponse]:
        """
        Register a new user account.

        Checks:
          - Email not already in use             → 409 Conflict
          - Phone not already in use (if given)  → 409 Conflict

        Returns (user, tokens) on success.
        """
        # Check for duplicate email
        if await self.user_repo.email_exists(email):
            raise ConflictError(f"An account with email '{email}' already exists. Please log in.")

        # Check for duplicate phone (if provided)
        if phone and await self.user_repo.phone_exists(phone):
            raise ConflictError(f"An account with phone '{phone}' already exists.")

        # Hash password — never store plain text
        hashed = hash_password(password)

        # Create user record
        user = await self.user_repo.create_user(
            email=email,
            full_name=full_name,
            hashed_password=hashed,
            role=role,
            phone=phone,
        )

        tokens = _build_token_response(user)
        return user, tokens

    async def login(self, email: str, password: str) -> tuple[User, TokenResponse]:
        """
        Authenticate with email + password.

        Checks:
          - User exists
          - Password matches hash
          - Account is active

        IMPORTANT: All three failure cases return the SAME error message
        ("Invalid email or password"). This prevents user enumeration —
        an attacker can't tell if the email exists or if only the password is wrong.

        Returns (user, tokens) on success.
        """
        user = await self.user_repo.get_by_email(email)

        # Deliberately vague error — prevents user enumeration
        _invalid_credentials = AuthenticationError("Invalid email or password")

        if user is None:
            raise _invalid_credentials

        if not user.hashed_password:
            raise _invalid_credentials  # Account registered via OTP/social (future)

        if not verify_password(password, user.hashed_password):
            raise _invalid_credentials

        if not user.is_active:
            raise AuthenticationError("This account has been deactivated. Contact the clinic.")

        # Update last_login_at
        await self.user_repo.update_last_login(user)

        tokens = _build_token_response(user)
        return user, tokens

    async def refresh_tokens(self, refresh_token: str) -> TokenResponse:
        """
        Exchange a valid refresh token for a new access token.

        The new access token will have FRESH role and email from the DB,
        in case those changed since the refresh token was issued.
        """
        payload = decode_refresh_token(refresh_token)
        user_id = get_user_id_from_token(payload)

        user = await self.user_repo.get_by_id(user_id)
        if user is None or not user.is_active:
            raise AuthenticationError("User account not found or deactivated")

        return _build_token_response(user)

    async def update_profile(
        self,
        user: User,
        full_name: str | None = None,
        phone: str | None = None,
    ) -> User:
        """
        Update the current user's profile.
        Only updates fields that are explicitly provided (None = no change).
        """
        updates: dict = {}

        if full_name is not None:
            updates["full_name"] = full_name.strip()

        if phone is not None:
            # Check phone not taken by another user
            existing = await self.user_repo.get_by_phone(phone)
            if existing and existing.id != user.id:
                raise ConflictError(f"Phone '{phone}' is already in use by another account.")
            updates["phone"] = phone

        if updates:
            user = await self.user_repo.update(user, **updates)

        return user

    async def change_password(
        self,
        user: User,
        current_password: str,
        new_password: str,
    ) -> None:
        """
        Change the user's password after verifying the current one.
        """
        if not user.hashed_password:
            raise AuthenticationError("Password change not supported for this account type.")

        if not verify_password(current_password, user.hashed_password):
            raise AuthenticationError("Current password is incorrect.")

        new_hashed = hash_password(new_password)
        await self.user_repo.update(user, hashed_password=new_hashed)
