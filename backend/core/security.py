"""JWT token management and password hashing.

Security model:
- Access token: short-lived (15 min) JWT for API authorization
- Refresh token: long-lived (7 days) for obtaining new access tokens
- Password hashing: bcrypt with configurable rounds
"""

from datetime import datetime, timedelta, timezone
from typing import Optional, Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from backend.config import get_settings, SecuritySettings

# Password hashing context
_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain text password against its bcrypt hash."""
    return _pwd_context.verify(plain_password, hashed_password)


def hash_password(password: str) -> str:
    """Create bcrypt hash of a password."""
    return _pwd_context.hash(password)


def create_access_token(
    subject: str,
    extra_claims: Optional[dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT access token.

    Args:
        subject: Usually the user ID.
        extra_claims: Additional claims to include (e.g., role, permissions).
        expires_delta: Custom expiration; defaults to settings.

    Returns:
        Encoded JWT string.
    """
    settings = get_settings().security

    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)

    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    claims = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        claims.update(extra_claims)

    return jwt.encode(claims, settings.secret_key, algorithm=settings.algorithm)


def create_refresh_token(
    subject: str,
    extra_claims: Optional[dict[str, Any]] = None,
    expires_delta: Optional[timedelta] = None,
) -> str:
    """Create a JWT refresh token (longer-lived)."""
    settings = get_settings().security

    if expires_delta is None:
        expires_delta = timedelta(days=settings.refresh_token_expire_days)

    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    claims = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }
    if extra_claims:
        claims.update(extra_claims)

    return jwt.encode(claims, settings.secret_key, algorithm=settings.algorithm)


def decode_token(token: str) -> Optional[dict[str, Any]]:
    """Decode and validate a JWT token.

    Returns:
        Token claims dict, or None if invalid/expired.
    """
    settings = get_settings().security
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.algorithm],
            options={"verify_exp": True},
        )
        return payload
    except JWTError:
        return None


def get_token_subject(token: str) -> Optional[str]:
    """Extract the subject claim from a token."""
    payload = decode_token(token)
    if payload is None:
        return None
    return payload.get("sub")
