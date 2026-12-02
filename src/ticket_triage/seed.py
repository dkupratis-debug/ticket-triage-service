"""Insert a few fictional tickets when the table is empty.

Run after migrations: ``python -m ticket_triage.seed``.
Each sample is written so the rules assign a different category.
"""

from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ticket_triage.db import get_session_factory
from ticket_triage.models import Ticket, TicketStatus
from ticket_triage.triage import triage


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
