"""Persisted tickets and users."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import Boolean, DateTime, Enum, String, Text, false, func, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class TicketStatus(StrEnum):
    """Lifecycle of a ticket. Names match the values stored in PostgreSQL."""

    open = "open"
    in_progress = "in_progress"
    resolved = "resolved"
    closed = "closed"


_ticket_status = Enum(
    TicketStatus,
    name="ticket_status",
    values_callable=lambda choices: [choice.value for choice in choices],
)


class Ticket(Base):
    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text())
    customer_email: Mapped[str] = mapped_column(String(320))
    status: Mapped[TicketStatus] = mapped_column(
        _ticket_status,
        default=TicketStatus.open,
        server_default=TicketStatus.open.value,
        index=True,
    )
    priority: Mapped[str | None] = mapped_column(String(32), default=None)
    # The priority the customer submitted. Null when the request omitted it.
    # ``priority`` remains the triage result, which can differ from this value.
    stated_priority: Mapped[str | None] = mapped_column(String(32), default=None)
    category: Mapped[str | None] = mapped_column(String(64), default=None)
    triage_reason: Mapped[str | None] = mapped_column(Text(), default=None)
    triage_overridden: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=false(),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )


class UserRole(StrEnum):
    """Who can do what. Names match the values stored in PostgreSQL."""

    agent = "agent"
    admin = "admin"


_user_role = Enum(
    UserRole,
    name="user_role",
    values_callable=lambda choices: [choice.value for choice in choices],
)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[UserRole] = mapped_column(_user_role)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=true()
    )
