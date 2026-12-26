"""Destructive reset used only by the public demo."""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from ticket_triage.config import demo_mode
from ticket_triage.models import Ticket, User
from ticket_triage.seed import DEV_ADMIN_EMAIL, DEV_AGENT_EMAIL, seed

# Create, triage, and override stay available. This stops the table from growing
# without bound on a free instance that strangers can write to.
DEMO_TICKET_LIMIT = 200
# PostgreSQL transaction lock used only for the demo count-and-insert path.
DEMO_CAP_LOCK_KEY = 582020


def reset_demo_data(session: Session) -> bool:
    """Restore the fictional seed set when demo mode is on.

    Deletes every ticket and every user who is not one of the two documented
    demo accounts, then inserts the five sample tickets and any missing demo
    user. Returns False immediately when demo mode is off, and changes nothing
    in that case. There is no HTTP route for this.
    """
    if not demo_mode():
        return False
    session.execute(delete(Ticket))
    session.execute(
        delete(User).where(User.email.notin_([DEV_ADMIN_EMAIL, DEV_AGENT_EMAIL]))
    )
    session.commit()
    seed(session)
    return True
