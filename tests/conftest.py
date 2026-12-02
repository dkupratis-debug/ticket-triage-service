"""Database setup for the ticket API tests.

The health test does not use these fixtures and does not need PostgreSQL.
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ticket_triage.db import get_engine
from ticket_triage.models import Ticket


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    if not os.environ.get("DATABASE_URL"):
        pytest.fail(
            "DATABASE_URL is not set. Start PostgreSQL and export "
            "DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage"
        )
    command.upgrade(Config("alembic.ini"), "head")
    database_engine = get_engine()
    yield database_engine
    database_engine.dispose()


@pytest.fixture(autouse=True)
def _empty_tickets(request: pytest.FixtureRequest) -> None:
    """Clear tickets before each database test. The health test does not opt in."""
    if request.node.get_closest_marker("uses_database") is None:
        return
    database_engine = request.getfixturevalue("engine")
    with Session(database_engine) as session:
        session.execute(delete(Ticket))
        session.commit()
