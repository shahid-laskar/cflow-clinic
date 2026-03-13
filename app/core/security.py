"""
ClinicFlow — Security: Password Hashing + JWT Tokens

Two responsibilities:
  1. Password hashing (bcrypt via passlib)
  2. JWT creation and decoding (python-jose)

WHY BCRYPT?
  bcrypt deliberately slow — makes brute-forcing password hashes computationally
  expensive. cost factor 12 = ~250ms per hash. Fast enough for login, too slow for
  an attacker with a stolen DB to brute-force meaningfully.

WHY TWO TOKENS?
  Access token  → short-lived (60 min). Sent with every API request.
                  If stolen, expires quickly.
  Refresh token → long-lived (30 days). Used ONLY to get new access tokens.
                  Stored in HttpOnly cookie or secure storage.
                  If stolen, server-side blocklist can revoke it.

JWT PAYLOAD STRUCTURE:
  {
    "sub":   "42",              # user.id as string (JWT standard: Subject)
    "email": "dr@clinic.in",
    "role":  "doctor",
    "type":  "access",          # "access" or "refresh"
    "exp":   1234567890,        # expiry timestamp (set by python-jose)
    "iat":   1234560000,        # issued-at timestamp
  }
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.exceptions import AuthenticationError

# ── Password Hashing ──────────────────────────────────────────────────────────
# CryptContext handles algorithm selection and future-proofing
# (if we upgrade from bcrypt to argon2 someday, passlib handles migration)
_pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=12,  # cost factor — increase for more security, less speed
)


def hash_password(plain_password: str) -> str:
    """
    Hash a plain-text password using bcrypt.
    Returns a string like: $2b$12$salt.hashedvalue
    Each call produces a DIFFERENT hash (bcrypt includes random salt).

    Usage:
        hashed = hash_password("MySecret123!")
        # Store hashed in DB — never store plain_password
    """
    return _pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """
    Verify a plain-text password against a bcrypt hash.
    Returns True if they match, False otherwise.
    Timing-safe — takes the same amount of time regardless of match.

    Usage:
        if not verify_password(form.password, user.hashed_password):
            raise AuthenticationError("Invalid credentials")
    """
    return _pwd_context.verify(plain_password, hashed_password)


# ── JWT Tokens ────────────────────────────────────────────────────────────────
def create_access_token(user_id: int, email: str, role: str) -> str:
    """
    Create a short-lived JWT access token.
    Expires in ACCESS_TOKEN_EXPIRE_MINUTES (default: 60 minutes).

    The token payload contains enough info to identify the user
    without a DB lookup on every request.
    """
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),  # "subject" — always a string per JWT spec
        "email": email,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user_id: int) -> str:
    """
    Create a long-lived JWT refresh token.
    Expires in REFRESH_TOKEN_EXPIRE_DAYS (default: 30 days).

    Minimal payload — only user_id. Role and email are NOT included
    because those can change and the refresh token lives for 30 days.
    The new access token will fetch fresh role/email when issued.
    """
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "type": "refresh",
        "iat": now,
        "exp": now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    }
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT access token.
    Raises AuthenticationError if:
      - Token is expired
      - Signature is invalid (wrong SECRET_KEY)
      - Token is a refresh token (wrong type)
      - Any other JWT error

    Returns the payload dict on success.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except JWTError as err:
        raise AuthenticationError("Token is invalid or expired") from err

    if payload.get("type") != "access":
        raise AuthenticationError("Invalid token type — access token required")

    return payload


def decode_refresh_token(token: str) -> dict[str, Any]:
    """
    Decode and validate a JWT refresh token.
    Used in POST /auth/refresh to issue a new access token.
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except JWTError as err:
        raise AuthenticationError("Refresh token is invalid or expired") from err

    if payload.get("type") != "refresh":
        raise AuthenticationError("Invalid token type — refresh token required")

    return payload


def get_user_id_from_token(payload: dict[str, Any]) -> int:
    """
    Extract and validate the user_id (sub claim) from a decoded token payload.
    Returns the integer user ID.
    """
    sub = payload.get("sub")
    if not sub:
        raise AuthenticationError("Token missing subject claim")
    try:
        return int(sub)
    except (ValueError, TypeError):
        raise AuthenticationError("Token subject is not a valid user ID")
