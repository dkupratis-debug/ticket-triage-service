"""Runtime settings read from the environment."""

import os

_DEFAULT_DATABASE_URL = (
    "postgresql+psycopg://ticket:ticket@localhost:5432/ticket_triage"
)


def normalize_database_url(url: str) -> str:
    """Rewrite a plain ``postgresql://`` URL so SQLAlchemy uses the psycopg 3 driver.

    A Neon URL is ``postgresql://user:pass@host/db?sslmode=require``. Only the
    scheme changes. ``sslmode`` stays in the query string, and the psycopg
    dialect passes it through as a connection argument.
    """
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def get_database_url() -> str:
    """Return the SQLAlchemy URL for the application database."""
    configured = os.environ.get("DATABASE_URL", _DEFAULT_DATABASE_URL)
    return normalize_database_url(configured)


def get_secret_key() -> str:
    """Return the JWT signing key.

    There is no default. A missing key is a misconfiguration.
    """
    key = os.environ.get("SECRET_KEY", "").strip()
    if not key:
        raise RuntimeError("SECRET_KEY is not set")
    return key


# Values published in this repository for local development and CI.
# They are not signing keys for a reachable service.
_PLACEHOLDER_SECRET_KEYS = frozenset(
    {
        "dev-only-change-me-not-a-real-secret",
        "ci-only-not-a-secret-do-not-reuse",
        "test-only-secret-not-for-production",
    }
)
_MIN_SECRET_KEY_LENGTH = 32


def allows_placeholder_secret() -> bool:
    """Local development and the test suite may use the published placeholders."""
    return os.environ.get("APP_ENV", "").strip().lower() in {"dev", "test"}


def validate_secret_key() -> None:
    """Refuse a placeholder or short signing key outside dev and test.

    The message does not include the key.
    """
    key = get_secret_key()
    if allows_placeholder_secret():
        return
    if key in _PLACEHOLDER_SECRET_KEYS:
        raise RuntimeError(
            "SECRET_KEY is a documented placeholder. "
            "Set a unique value of at least 32 characters, "
            "or set APP_ENV=dev or APP_ENV=test for a local run."
        )
    if len(key) < _MIN_SECRET_KEY_LENGTH:
        raise RuntimeError("SECRET_KEY must be at least 32 characters.")


def get_cors_origins() -> list[str]:
    """Return allowed browser origins. ``*`` is rejected.

    An unset variable allows the Vite dev server. An empty value allows none.
    """
    raw = os.environ.get("CORS_ORIGINS", "http://localhost:5173")
    origins = [part.strip() for part in raw.split(",") if part.strip()]
    if any(origin == "*" for origin in origins):
        raise RuntimeError("CORS_ORIGINS must list explicit origins, not *")
    return origins


def get_port() -> int:
    """Return the port Uvicorn should bind.

    Render sets ``PORT``. Local runs and Compose leave it unset and use 8000.
    """
    raw = os.environ.get("PORT", "8000").strip()
    if raw == "":
        raw = "8000"
    try:
        port = int(raw)
    except ValueError as exc:
        raise RuntimeError("PORT must be an integer") from exc
    if port < 1 or port > 65535:
        raise RuntimeError("PORT must be between 1 and 65535")
    return port


_SEED_ON_START_VALUES = frozenset({"1", "true", "yes", "on"})


def trust_proxy() -> bool:
    """Return whether ``X-Forwarded-For`` and ``CF-Connecting-IP`` are trusted.

    Render's edge sets those headers. A client that can reach the process
    directly can set them too, so they are ignored unless this is on.
    """
    raw = os.environ.get("TRUST_PROXY", "").strip().lower()
    return raw in _SEED_ON_START_VALUES


def demo_mode() -> bool:
    """Return whether this process is the public demo.

    Unset, empty, and any value other than ``1``, ``true``, ``yes``, or
    ``on`` leave demo mode off. Demo mode blocks account changes and, on
    startup, replaces tickets with the fictional seed set.
    """
    raw = os.environ.get("DEMO_MODE", "").strip().lower()
    return raw in _SEED_ON_START_VALUES


def seed_on_start() -> bool:
    """Return whether startup should insert the fictional demo data.

    Unset, empty, and any value other than ``1``, ``true``, ``yes``, or
    ``on`` leave seeding off. The seed itself skips rows that already exist.
    """
    raw = os.environ.get("SEED_ON_START", "").strip().lower()
    return raw in _SEED_ON_START_VALUES


def get_token_ttl_minutes() -> int:
    """Return how long an access token stays valid."""
    raw = os.environ.get("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    try:
        minutes = int(raw)
    except ValueError as exc:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be an integer") from exc
    if minutes < 1:
        raise RuntimeError("ACCESS_TOKEN_EXPIRE_MINUTES must be at least 1")
    return minutes
