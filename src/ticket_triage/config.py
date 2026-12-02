"""Runtime settings read from the environment."""

import os

_DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://ticket:ticket@localhost:5432/ticket_triage"
)


def get_database_url() -> str:
    """Return the SQLAlchemy URL, forcing the psycopg 3 driver.

    Compose and `.env.example` use a plain `postgresql://` URL. SQLAlchemy
    needs the driver name, so that form is rewritten and left otherwise unchanged.
    """
    url = os.environ.get("DATABASE_URL", _DEFAULT_DATABASE_URL)
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url
