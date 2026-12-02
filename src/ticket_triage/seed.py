"""Insert a few fictional tickets when the table is empty.

Run after migrations: ``python -m ticket_triage.seed``.
"""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticket_triage.db import get_session_factory
from ticket_triage.models import Ticket, TicketStatus


def _sample_tickets() -> list[Ticket]:
    return [
        Ticket(
            title="Password reset link expired",
            description="The reset link in the email says it is no longer valid.",
            customer_email="alex.morgan@example.com",
            status=TicketStatus.open,
        ),
        Ticket(
            title="Invoice shows the wrong tax",
            description="April's invoice charges tax for the wrong state.",
            customer_email="jordan.lee@example.com",
            status=TicketStatus.in_progress,
        ),
        Ticket(
            title="Cannot upload a PDF",
            description="The attachment form ignores a PDF. A PNG works.",
            customer_email="sam.patel@example.com",
            status=TicketStatus.resolved,
        ),
        Ticket(
            title="Where is the shipment?",
            description="The order says shipped, but there is no tracking number.",
            customer_email="riley.chen@example.com",
            status=TicketStatus.closed,
        ),
    ]


def seed(session: Session) -> int:
    """Insert the sample tickets. Return how many rows were inserted.

    A second run does nothing so the command is safe to repeat.
    """
    samples = _sample_tickets()
    existing = session.scalar(select(func.count()).select_from(Ticket))
    if existing:
        return 0
    session.add_all(samples)
    session.commit()
    return len(samples)


def main() -> None:
    session = get_session_factory()()
    try:
        inserted = seed(session)
    finally:
        session.close()
    if inserted == 0:
        print("Tickets already present; nothing to seed.")
        return
    print(f"Seeded {inserted} fictional tickets.")


if __name__ == "__main__":
    main()
