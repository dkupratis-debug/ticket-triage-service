"""Insert fictional tickets and two dev-only users.

Run after migrations: ``python -m ticket_triage.seed``.
Tickets are inserted only when the table is empty. The dev users are
inserted when their emails are missing. Passwords are for local
development and are documented in the README.
"""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticket_triage.db import get_session_factory
from ticket_triage.models import Ticket, TicketStatus, User, UserRole
from ticket_triage.security import hash_password
from ticket_triage.triage import triage

# Local development only. These are not production credentials.
DEV_ADMIN_EMAIL = "admin@example.com"
DEV_ADMIN_PASSWORD = "dev-admin-password"
DEV_AGENT_EMAIL = "agent@example.com"
DEV_AGENT_PASSWORD = "dev-agent-password"


@dataclass(frozen=True)
class SampleTicket:
    title: str
    description: str
    customer_email: str
    status: TicketStatus


SAMPLES: tuple[SampleTicket, ...] = (
    SampleTicket(
        title="Cannot sign in",
        description="The sign-in page enters a login loop and I cannot sign in.",
        customer_email="alex.morgan@example.com",
        status=TicketStatus.open,
    ),
    SampleTicket(
        title="Invoice shows the wrong tax",
        description="April's invoice charges tax for the wrong state.",
        customer_email="jordan.lee@example.com",
        status=TicketStatus.in_progress,
    ),
    SampleTicket(
        title="Cannot upload a PDF",
        description="The upload never finishes. The page shows error 500.",
        customer_email="sam.patel@example.com",
        status=TicketStatus.resolved,
    ),
    SampleTicket(
        title="Where is the shipment?",
        description="How do I find the tracking number? The order says shipped.",
        customer_email="riley.chen@example.com",
        status=TicketStatus.closed,
    ),
    SampleTicket(
        title="Footer colour is wrong",
        description="The wording in the footer uses the wrong colour.",
        customer_email="casey.nguyen@example.com",
        status=TicketStatus.open,
    ),
)


def _sample_tickets() -> list[Ticket]:
    tickets: list[Ticket] = []
    for sample in SAMPLES:
        decision = triage(sample.title, sample.description)
        tickets.append(
            Ticket(
                title=sample.title,
                description=sample.description,
                customer_email=sample.customer_email,
                status=sample.status,
                priority=decision.priority.value,
                category=decision.category.value,
                triage_reason=decision.reason,
                triage_overridden=False,
            )
        )
    return tickets


def dev_users() -> list[User]:
    """The two local-development accounts, with hashed passwords."""
    return [
        User(
            email=DEV_ADMIN_EMAIL,
            hashed_password=hash_password(DEV_ADMIN_PASSWORD),
            role=UserRole.admin,
            is_active=True,
        ),
        User(
            email=DEV_AGENT_EMAIL,
            hashed_password=hash_password(DEV_AGENT_PASSWORD),
            role=UserRole.agent,
            is_active=True,
        ),
    ]


def seed(session: Session) -> tuple[int, int]:
    """Insert sample tickets and any missing dev users.

    Returns ``(tickets_inserted, users_inserted)``. Ticket seeding is skipped
    when the table already has rows. Each dev user is skipped when that email
    is already present.
    """
    existing_tickets = session.scalar(select(func.count()).select_from(Ticket))
    tickets = [] if existing_tickets else _sample_tickets()
    users = [
        user
        for user in dev_users()
        if session.scalar(select(User.id).where(User.email == user.email)) is None
    ]
    session.add_all([*tickets, *users])
    session.commit()
    return len(tickets), len(users)


def main() -> None:
    session = get_session_factory()()
    try:
        tickets, users = seed(session)
    finally:
        session.close()
    if tickets == 0:
        print("Tickets already present; nothing to seed.")
    else:
        print(f"Seeded {tickets} fictional tickets.")
    if users == 0:
        print("Dev users already present.")
    else:
        print(f"Seeded {users} dev users. Passwords are in the README.")


if __name__ == "__main__":
    main()
