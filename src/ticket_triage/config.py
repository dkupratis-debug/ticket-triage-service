"""Runtime settings read from the environment."""

import os

_DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://ticket:ticket@localhost:5432/ticket_triage"
)


def normalize_database_url(url: str) -> str:
    """Rewrite a plain ``postgresql://`` URL so SQLAlchemy uses the psycopg 3 driver."""
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def get_database_url() -> str:
    """Return the SQLAlchemy URL for the application database."""
    configured = os.environ.get("DATABASE_URL", _DEFAULT_DATABASE_URL)
    return normalize_database_url(configured)
