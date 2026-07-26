"""
Authentication routes.

`POST /auth/login` is the one public, unauthenticated route in this
module — everywhere else in the API, mutating (POST/PATCH/DELETE)
endpoints require the bearer token this route issues (see
`app.auth.dependencies.get_current_user`). Uses the standard OAuth2
"password" grant shape (`OAuth2PasswordRequestForm`) purely so Swagger
UI's built-in "Authorize" button works out of the box.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import BaseModel

from app.auth.password import verify_password
from app.auth.security import create_access_token
from app.core.config import get_settings

router = APIRouter()

settings = get_settings()


class TokenResponse(BaseModel):
    """Response shape for a successful login."""

    access_token: str
    token_type: str = "bearer"


@router.post(
    "/auth/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    tags=["auth"],
    summary="Log in and obtain a JWT access token",
)
async def login(
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
) -> TokenResponse:
    """
    Exchange the configured admin username/password for a JWT access
    token. There is no `User` table (see `Settings.admin_username` /
    `admin_password_hash`) — this checks against the single configured
    admin account, not a database.
    """
    if form_data.username != settings.admin_username or not verify_password(
        form_data.password, settings.admin_password_hash
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    access_token = create_access_token(subject=form_data.username)
    return TokenResponse(access_token=access_token, token_type="bearer")
