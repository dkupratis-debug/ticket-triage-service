"""Admin endpoints for creating and listing users."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from ticket_triage.config import demo_mode
from ticket_triage.models import User
from ticket_triage.schemas import UserCreate, UserRead
from ticket_triage.security import CurrentAdmin, DbSession, hash_password

router = APIRouter(prefix="/users", tags=["users"])


def reject_demo_user_changes() -> None:
    """The public demo has no account-management API."""
    if demo_mode():
        raise HTTPException(
            status_code=403,
            detail="The public demo does not create or change user accounts.",
        )


@router.post("", response_model=UserRead, status_code=201)
def create_user(
    payload: UserCreate,
    _: Annotated[None, Depends(reject_demo_user_changes)],
    _admin: CurrentAdmin,
    session: DbSession,
) -> User:
    email = str(payload.email).strip().lower()
    existing = session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise HTTPException(
            status_code=409, detail="A user with this email already exists"
        )
    user = User(
        email=email,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return user


@router.get("", response_model=list[UserRead])
def list_users(_: CurrentAdmin, session: DbSession) -> list[User]:
    return list(session.scalars(select(User).order_by(User.id)).all())
