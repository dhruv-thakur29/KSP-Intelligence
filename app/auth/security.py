"""
JWT access-token creation and decoding.

Reads algorithm/secret/expiry from `Settings` (`app/core/config.py`) —
already has `jwt_secret_key`, `jwt_algorithm`,
`jwt_access_token_expire_minutes` — so nothing here duplicates
configuration that already exists.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt

from app.core.config import get_settings

settings = get_settings()


class TokenError(Exception):
    """Raised when a bearer token is missing, malformed, or expired."""


def create_access_token(
    subject: str, *, expires_delta: timedelta | None = None
) -> str:
    """
    Build a signed JWT for `subject` (the username).

    `expires_delta` overrides `settings.jwt_access_token_expire_minutes`
    for callers that need a non-default lifetime (none currently do —
    kept as a parameter so tests/future auth flows don't have to
    reimplement the claims shape to get one).
    """
    now = datetime.now(timezone.utc)
    expire = now + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.jwt_access_token_expire_minutes)
    )
    payload: dict[str, Any] = {"sub": subject, "iat": now, "exp": expire}
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT, raising `TokenError` if it's invalid/expired."""
    try:
        return jwt.decode(
            token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
        )
    except JWTError as exc:
        raise TokenError("Could not validate credentials") from exc
