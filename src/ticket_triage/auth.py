"""Login and the current-user endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from ticket_triage.models import User
from ticket_triage.schemas import Token, UserRead
from ticket_triage.security import (
    CurrentUser,
    DbSession,
    create_access_token,
    verify_password,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/token", response_model=Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: DbSession,
) -> Token:
    """Exchange an email and password for a short-lived bearer token.

    The form field is named ``username`` because that is the OAuth2 password
    flow. Send the user's email there.
    """
    email = form.username.strip().lower()
    user = session.scalar(select(User).where(User.email == email))
    hashed = user.hashed_password if user is not None else None
    if not verify_password(form.password, hashed) or user is None or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = create_access_token(email=user.email, role=user.role)
    return Token(access_token=token, token_type="bearer")


@router.get("/me", response_model=UserRead)
def me(user: CurrentUser) -> User:
    return user
