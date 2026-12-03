"""Startup hook: reset demo data only when DEMO_MODE is on.

Run after migrations: ``python -m ticket_triage.demo_reset``.
"""

from ticket_triage.config import demo_mode
from ticket_triage.db import get_session_factory
from ticket_triage.demo import reset_demo_data


def main() -> None:
    if not demo_mode():
        print("DEMO_MODE is off. Demo data was not reset.")
        return
    session = get_session_factory()()
    try:
        reset_demo_data(session)
    finally:
        session.close()
    print("Reset demo data to the fictional tickets and the two demo users.")


if __name__ == "__main__":
    main()
