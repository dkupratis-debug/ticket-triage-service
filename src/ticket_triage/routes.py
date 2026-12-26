"""Ticket HTTP routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ticket_triage.config import demo_mode
from ticket_triage.db import get_session
from ticket_triage.demo import DEMO_CAP_LOCK_KEY, DEMO_TICKET_LIMIT
from ticket_triage.models import Ticket, TicketStatus, User, UserRole
from ticket_triage.schemas import TicketCreate, TicketRead, TicketUpdate
from ticket_triage.security import CurrentUser
from ticket_triage.triage import TicketCategory, TicketPriority, triage

router = APIRouter(prefix="/tickets", tags=["tickets"])

DbSession = Annotated[Session, Depends(get_session)]


def _get_or_404(session: Session, ticket_id: int) -> Ticket:
    ticket = session.get(Ticket, ticket_id)
    if ticket is None:
        raise HTTPException(status_code=404, detail="Ticket not found")
    return ticket


def _save(session: Session, ticket: Ticket) -> Ticket:
    session.add(ticket)
    session.commit()
    session.refresh(ticket)
    return ticket


def _apply_triage(ticket: Ticket, stated_priority: str | None = None) -> None:
    decision = triage(ticket.title, ticket.description, stated_priority)
    ticket.priority = decision.priority.value
    ticket.category = decision.category.value
    ticket.triage_reason = decision.reason
    ticket.triage_overridden = False


def _reject_demo_ticket_overflow(session: Session) -> None:
    """Reserve the demo's remaining capacity until create commits or rolls back.

    Concurrent transactions must count after the preceding create finishes;
    otherwise two requests can both claim the final slot.
    """
    if not demo_mode():
        return
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"), {"key": DEMO_CAP_LOCK_KEY}
    )
    count = session.scalar(select(func.count()).select_from(Ticket)) or 0
    if count >= DEMO_TICKET_LIMIT:
        raise HTTPException(
            status_code=403,
            detail=(
                f"The demo holds at most {DEMO_TICKET_LIMIT} tickets. "
                "Restarting the service restores the sample set."
            ),
        )


def _reject_agent_close(user: User, status: TicketStatus | None) -> None:
    if status == TicketStatus.closed and user.role != UserRole.admin:
        raise HTTPException(status_code=403, detail="Only an admin can close a ticket")


def _manual_reason(ticket: Ticket) -> str:
    return (
        "Manual override. "
        f"Priority is {ticket.priority} and category is {ticket.category}; "
        "automatic triage will not replace them."
    )


@router.post("", response_model=TicketRead, status_code=201)
def create_ticket(
    payload: TicketCreate, user: CurrentUser, session: DbSession
) -> Ticket:
    _reject_agent_close(user, payload.status)
    _reject_demo_ticket_overflow(session)
    stated = payload.priority.value if payload.priority is not None else None
    ticket = Ticket(
        title=payload.title,
        description=payload.description,
        customer_email=str(payload.customer_email),
        status=payload.status,
        stated_priority=stated,
    )
    _apply_triage(ticket, stated)
    return _save(session, ticket)


@router.get("", response_model=list[TicketRead])
def list_tickets(
    _user: CurrentUser,
    session: DbSession,
    status: Annotated[TicketStatus | None, Query()] = None,
    category: Annotated[TicketCategory | None, Query()] = None,
    priority: Annotated[TicketPriority | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Ticket]:
    """Newest first. Filters and ``limit``/``offset`` run in the database."""
    statement = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    if status is not None:
        statement = statement.where(Ticket.status == status)
    if category is not None:
        statement = statement.where(Ticket.category == category.value)
    if priority is not None:
        statement = statement.where(Ticket.priority == priority.value)
    statement = statement.limit(limit).offset(offset)
    return list(session.scalars(statement).all())


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: int, _user: CurrentUser, session: DbSession) -> Ticket:
    return _get_or_404(session, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketRead)
def update_ticket(
    ticket_id: int,
    payload: TicketUpdate,
    user: CurrentUser,
    session: DbSession,
) -> Ticket:
    ticket = _get_or_404(session, ticket_id)
    changes = payload.model_dump(exclude_unset=True)
    if changes.get("status") == TicketStatus.closed:
        _reject_agent_close(user, TicketStatus.closed)
    for field, value in changes.items():
        setattr(ticket, field, value)
    if "priority" in changes or "category" in changes:
        ticket.triage_overridden = True
        ticket.triage_reason = _manual_reason(ticket)
    return _save(session, ticket)


@router.post("/{ticket_id}/retriage", response_model=TicketRead)
def retriage_ticket(ticket_id: int, _user: CurrentUser, session: DbSession) -> Ticket:
    """Run the rules again. A manual priority or category is left in place."""
    ticket = _get_or_404(session, ticket_id)
    if ticket.triage_overridden:
        return ticket
    _apply_triage(ticket)
    return _save(session, ticket)
