"""
ClinicFlow — Auth Schemas (Pydantic v2)

Schemas are the API contract — what the client sends and what we return.
They are SEPARATE from models (SQLAlchemy). This is deliberate:
  - Models define how data is stored in the DB
  - Schemas define how data moves over the API
  - A model may have fields we never expose (hashed_password)
  - An API response may combine fields from multiple models

PYDANTIC v2 KEY PATTERNS USED HERE:
  - model_config = ConfigDict(from_attributes=True)
      Allows creating a schema from a SQLAlchemy model instance:
      UserResponse.model_validate(user_db_object)
  - @field_validator
      Custom validation logic (e.g., password strength)
  - Annotated[str, Field(min_length=8)]
      Inline constraints — Pydantic enforces automatically
"""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole

# ── Request Schemas (what the client sends) ───────────────────────────────────


class RegisterRequest(BaseModel):
    """POST /auth/register"""

    full_name: str = Field(min_length=2, max_length=100, examples=["Dr. Priya Sharma"])
    email: EmailStr = Field(examples=["priya@clinic.in"])
    phone: str | None = Field(
        default=None,
        pattern=r"^[6-9]\d{9}$",  # Indian mobile: starts 6-9, exactly 10 digits
        examples=["9876543210"],
        description="10-digit Indian mobile number (optional)",
    )
    password: str = Field(min_length=8, max_length=100, examples=["SecurePass123!"])

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, v: str) -> str:
        """
        Enforce minimum password complexity:
          - At least 8 characters (enforced by Field min_length)
          - At least one letter
          - At least one digit
        Not overly strict — usability matters more than arbitrary complexity rules.
        """
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        return v

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, v: str) -> str:
        """Store emails lowercase — prevents duplicate accounts via case differences."""
        return v.lower().strip()

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v: str) -> str:
        return v.strip()


class LoginRequest(BaseModel):
    """POST /auth/login"""

    email: EmailStr = Field(examples=["priya@clinic.in"])
    password: str = Field(examples=["SecurePass123!"])

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, v: str) -> str:
        return v.lower().strip()


class RefreshRequest(BaseModel):
    """POST /auth/refresh"""

    refresh_token: str = Field(description="The refresh token received at login")


class ChangePasswordRequest(BaseModel):
    """PATCH /auth/me (password change)"""

    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=100)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if not re.search(r"[A-Za-z]", v):
            raise ValueError("Password must contain at least one letter")
        if not re.search(r"\d", v):
            raise ValueError("Password must contain at least one digit")
        return v


class UpdateProfileRequest(BaseModel):
    """PATCH /auth/me (profile update — any field optional)"""

    full_name: str | None = Field(default=None, min_length=2, max_length=100)
    phone: str | None = Field(
        default=None,
        pattern=r"^[6-9]\d{9}$",
    )


# ── Response Schemas (what we return) ─────────────────────────────────────────


class UserResponse(BaseModel):
    """
    Public user representation — NEVER include hashed_password here.
    from_attributes=True lets us do: UserResponse.model_validate(user_orm_object)
    """

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    phone: str | None
    full_name: str
    role: UserRole
    is_active: bool
    email_verified: bool
    created_at: datetime


class TokenResponse(BaseModel):
    """
    Returned after successful login or token refresh.
    The client stores both tokens:
      - access_token  → sent as Authorization: Bearer <token> on every request
      - refresh_token → stored securely, used only to get a new access_token
    """

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int  # access token lifetime in seconds


class LoginResponse(BaseModel):
    """POST /auth/login response — tokens + user profile."""

    tokens: TokenResponse
    user: UserResponse


class RegisterResponse(BaseModel):
    """POST /auth/register response — tokens + user profile."""

    tokens: TokenResponse
    user: UserResponse


class MessageResponse(BaseModel):
    """Generic success message response."""

    message: str
