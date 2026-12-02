"""Password hashing and login-token checks.

Passwords are hashed with Argon2id through pwdlib. The comparison is the
library's, which does not stop at the first mismatched byte. Tokens are
JWTs signed with ``SECRET_KEY``. The role used for authorization is loaded
from the database, not trusted from the token body.
"""

from datetime import UTC, datetime, timedelta
from typing import Annotated, NoReturn

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import PwdlibError
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticket_triage.config import get_secret_key, get_token_ttl_minutes
from ticket_triage.db import get_session
from ticket_triage.models import User, UserRole

_hasher = PasswordHash.recommended()
_placeholder_hash: str | None = None
_ALGORITHM = "HS256"
_bearer = OAuth2PasswordBearer(tokenUrl="/auth/token")

DbSession = Annotated[Session, Depends(get_session)]


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, hashed: str | None) -> bool:
    """Return whether ``password`` matches ``hashed``.

    A missing hash still runs a verification against a placeholder so the
    response time does not reveal that the email is unknown.
    """
    candidate = hashed if hashed else _get_placeholder_hash()
    try:
        matched = _hasher.verify(password, candidate)
    except PwdlibError:
        return False
    return bool(matched) and hashed is not None


def create_access_token(*, email: str, role: UserRole) -> str:
    expires = datetime.now(UTC) + timedelta(minutes=get_token_ttl_minutes())
    payload = {"sub": email, "role": role.value, "exp": expires}
    token = jwt.encode(payload, get_secret_key(), algorithm=_ALGORITHM)
    if not isinstance(token, str):
        raise RuntimeError("JWT encoder did not return a string")
    return token


def require_user(token: Annotated[str, Depends(_bearer)], session: DbSession) -> User:
    """Load the active user named by a valid token, or raise 401."""
    email = _email_from_token(token)
    user = session.scalar(select(User).where(User.email == email))
    if user is None or not user.is_active:
        _unauthorized("Could not validate credentials")
    return user


def require_admin(user: Annotated[User, Depends(require_user)]) -> User:
    if user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Admin role required")
    return user


CurrentUser = Annotated[User, Depends(require_user)]
CurrentAdmin = Annotated[User, Depends(require_admin)]


def _get_placeholder_hash() -> str:
    global _placeholder_hash
    if _placeholder_hash is None:
        _placeholder_hash = _hasher.hash("placeholder-not-a-password")
    return _placeholder_hash


def _email_from_token(token: str) -> str:
    try:
        payload = jwt.decode(
            token,
            get_secret_key(),
            algorithms=[_ALGORITHM],
            options={"require": ["exp", "sub"]},
        )
    except ExpiredSignatureError:
        _unauthorized("Token has expired")
    except InvalidTokenError:
        _unauthorized("Could not validate credentials")
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        _unauthorized("Could not validate credentials")
    return subject


def _unauthorized(detail: str) -> NoReturn:
    raise HTTPException(
        status_code=401,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )
