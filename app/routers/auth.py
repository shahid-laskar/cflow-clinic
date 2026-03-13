"""
ClinicFlow — Auth Router

Route handlers are intentionally thin:
  1. Validate input (Pydantic does this automatically)
  2. Call the service
  3. Return the response schema

No business logic here — all decisions live in AuthService.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_async_db
from app.core.dependencies import CurrentUser
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UpdateProfileRequest,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

# Dependency shorthand
DbDep = Annotated[AsyncSession, Depends(get_async_db)]


def get_auth_service(db: DbDep) -> AuthService:
    """Create AuthService with the current request's DB session."""
    return AuthService(db)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


# ── POST /auth/register ───────────────────────────────────────────────────────
@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new patient account",
    description=(
        "Creates a new patient account and returns JWT tokens. "
        "Staff and admin accounts are created by the clinic admin, not via this endpoint."
    ),
)
async def register(body: RegisterRequest, svc: AuthServiceDep) -> RegisterResponse:
    user, tokens = await svc.register(
        email=body.email,
        full_name=body.full_name,
        password=body.password,
        phone=body.phone,
    )
    return RegisterResponse(
        tokens=tokens,
        user=UserResponse.model_validate(user),
    )


# ── POST /auth/login ──────────────────────────────────────────────────────────
@router.post(
    "/login",
    response_model=LoginResponse,
    summary="Login with email and password",
    description="Returns access token (60 min) and refresh token (30 days).",
)
async def login(body: LoginRequest, svc: AuthServiceDep) -> LoginResponse:
    user, tokens = await svc.login(email=body.email, password=body.password)
    return LoginResponse(
        tokens=tokens,
        user=UserResponse.model_validate(user),
    )


# ── POST /auth/refresh ────────────────────────────────────────────────────────
@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
    description=(
        "Exchange a valid refresh token for a new access token. "
        "Call this when the access token expires (401 response)."
    ),
)
async def refresh(body: RefreshRequest, svc: AuthServiceDep) -> TokenResponse:
    return await svc.refresh_tokens(body.refresh_token)


# ── GET /auth/me ──────────────────────────────────────────────────────────────
@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
    description="Returns the profile of the authenticated user.",
)
async def get_me(current_user: CurrentUser) -> UserResponse:
    # current_user is already loaded by the dependency — no DB query needed
    return UserResponse.model_validate(current_user)


# ── PATCH /auth/me ────────────────────────────────────────────────────────────
@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update own profile",
    description="Update name or phone number. All fields optional.",
)
async def update_me(
    body: UpdateProfileRequest,
    current_user: CurrentUser,
    svc: AuthServiceDep,
) -> UserResponse:
    updated_user = await svc.update_profile(
        user=current_user,
        full_name=body.full_name,
        phone=body.phone,
    )
    return UserResponse.model_validate(updated_user)


# ── POST /auth/me/change-password ─────────────────────────────────────────────
@router.post(
    "/me/change-password",
    response_model=MessageResponse,
    summary="Change password",
    description="Change password after verifying the current one.",
)
async def change_password(
    body: ChangePasswordRequest,
    current_user: CurrentUser,
    svc: AuthServiceDep,
) -> MessageResponse:
    await svc.change_password(
        user=current_user,
        current_password=body.current_password,
        new_password=body.new_password,
    )
    return MessageResponse(message="Password changed successfully.")


# ── POST /auth/logout ─────────────────────────────────────────────────────────
@router.post(
    "/logout",
    response_model=MessageResponse,
    summary="Logout",
    description=(
        "Clears server-side session state. "
        "The client must also discard the tokens locally. "
        "Note: JWTs are stateless — until expiry, the access token remains technically "
        "valid. Add a token blocklist (Redis) in Phase 6 for full revocation."
    ),
)
async def logout(current_user: CurrentUser) -> MessageResponse:
    # Phase 1: stateless logout — client discards tokens
    # Phase 6: add Redis blocklist for server-side revocation
    return MessageResponse(message=f"Logged out successfully. Goodbye, {current_user.full_name}.")
