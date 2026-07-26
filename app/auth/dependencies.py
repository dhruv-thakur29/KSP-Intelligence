"""
Auth dependencies for protected routes.

`get_current_user` is what route files import (see
`app/api/routes/*.py`) to require a valid bearer token on a given
endpoint: `Annotated[str, Depends(get_current_user)]` as a parameter is
enough to protect a handler; the dependency itself raises
`HTTPException(401)` on a missing/invalid/expired token, which is what
FastAPI's default handling already renders correctly (no custom handler
needed for that one, unlike the service-layer LookupError/ValueError —
see `app/core/handlers.py`).
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.auth.security import TokenError, decode_access_token
from app.core.config import get_settings

settings = get_settings()

# tokenUrl points at the login route added in app/api/routes/auth.py —
# only used to populate the "Authorize" flow in the Swagger UI, the
# dependency itself just expects an `Authorization: Bearer <token>` header.
oauth2_scheme = OAuth2PasswordBearer(
    tokenUrl=f"{settings.api_v1_prefix}/auth/login", auto_error=True
)

_CREDENTIALS_EXCEPTION = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
) -> str:
    """
    Validate the bearer token and return the username it was issued for.

    There is no `User` table (see `Settings.admin_username` /
    `admin_password_hash` in `app/core/config.py`), so "the current
    user" is just the token's validated `sub` claim, checked against the
    single configured admin account — not a DB lookup.
    """
    try:
        payload = decode_access_token(token)
    except TokenError as exc:
        raise _CREDENTIALS_EXCEPTION from exc

    username = payload.get("sub")
    if username != settings.admin_username:
        raise _CREDENTIALS_EXCEPTION
    return username


CurrentUserDep = Annotated[str, Depends(get_current_user)]
