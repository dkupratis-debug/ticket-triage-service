"""Database setup for the ticket API tests.

The health test does not use these fixtures and does not need PostgreSQL.
Ticket tests use a separate database, ``ticket_triage_test``, and never
delete rows from the application's database.
"""

import os
from collections.abc import Iterator

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, delete, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import Session, sessionmaker

from ticket_triage.config import normalize_database_url
from ticket_triage.db import get_session
from ticket_triage.main import app
from ticket_triage.models import Ticket, User
from ticket_triage.rate_limit import login_limiter
from ticket_triage.seed import dev_users

# The suite uses the published placeholder key. Production refuses that key.
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("SECRET_KEY", "test-only-secret-not-for-production")

TEST_DATABASE = "ticket_triage_test"


def _database_url(database: str) -> str:
    configured = os.environ.get("DATABASE_URL")
    if not configured:
        pytest.fail(
            "DATABASE_URL is not set. Start PostgreSQL and export "
            "DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage"
        )
    url = make_url(normalize_database_url(configured)).set(database=database)
    return url.render_as_string(hide_password=False)


def _ensure_test_database() -> None:
    admin = create_engine(
        _database_url("postgres"),
        isolation_level="AUTOCOMMIT",
        pool_pre_ping=True,
    )
    try:
        with admin.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE},
            ).scalar()
            if exists is None:
                connection.execute(text(f'CREATE DATABASE "{TEST_DATABASE}"'))
    finally:
        admin.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    """Migrate ``ticket_triage_test`` and yield an engine bound to it."""
    os.environ.setdefault("SECRET_KEY", "test-only-secret-not-for-production")
    os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    _ensure_test_database()
    test_url = _database_url(TEST_DATABASE)
    previous = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_url
    try:
        command.upgrade(Config("alembic.ini"), "head")
    finally:
        if previous is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = previous
    test_engine = create_engine(test_url, pool_pre_ping=True)
    if test_engine.url.database != TEST_DATABASE:
        test_engine.dispose()
        raise RuntimeError(f"test engine is not using {TEST_DATABASE}")
    try:
        yield test_engine
    finally:
        test_engine.dispose()


@pytest.fixture(autouse=True)
def _reset_login_limiter() -> Iterator[None]:
    """Each test starts with an empty login window."""
    login_limiter.reset()
    yield
    login_limiter.reset()


@pytest.fixture(autouse=True)
def _isolate_ticket_tests(request: pytest.FixtureRequest) -> Iterator[None]:
    """Point the app at the test database and clear it before each test."""
    if request.node.get_closest_marker("uses_database") is None:
        yield
        return

    test_engine = request.getfixturevalue("engine")
    if test_engine.url.database != TEST_DATABASE:
        raise RuntimeError("refusing to reset a database other than the test database")

    with Session(test_engine) as session:
        session.execute(delete(Ticket))
        session.execute(delete(User))
        session.add_all(dev_users())
        session.commit()

    factory = sessionmaker(bind=test_engine)

    def get_test_session() -> Iterator[Session]:
        session = factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = get_test_session
    try:
        yield
    finally:
        app.dependency_overrides.pop(get_session, None)
