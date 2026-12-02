"""Ticket HTTP routes."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ticket_triage.db import get_session
from ticket_triage.models import Ticket, TicketStatus
from ticket_triage.schemas import TicketCreate, TicketRead, TicketUpdate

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


@router.post("", response_model=TicketRead, status_code=201)
def create_ticket(payload: TicketCreate, session: DbSession) -> Ticket:
    ticket = Ticket(
        title=payload.title,
        description=payload.description,
        customer_email=str(payload.customer_email),
        status=payload.status,
        priority=payload.priority,
        category=payload.category,
    )
    return _save(session, ticket)


@router.get("", response_model=list[TicketRead])
def list_tickets(
    session: DbSession,
    status: Annotated[TicketStatus | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[Ticket]:
    """Newest tickets first. ``status`` filters; ``limit`` and ``offset`` page."""
    statement = select(Ticket).order_by(Ticket.created_at.desc(), Ticket.id.desc())
    if status is not None:
        statement = statement.where(Ticket.status == status)
    statement = statement.limit(limit).offset(offset)
    return list(session.scalars(statement).all())


@router.get("/{ticket_id}", response_model=TicketRead)
def get_ticket(ticket_id: int, session: DbSession) -> Ticket:
    return _get_or_404(session, ticket_id)


@router.patch("/{ticket_id}", response_model=TicketRead)
def update_ticket(ticket_id: int, payload: TicketUpdate, session: DbSession) -> Ticket:
    ticket = _get_or_404(session, ticket_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(ticket, field, value)
    return _save(session, ticket)
