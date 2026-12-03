"""Settings that do not need a database."""

import pytest
from sqlalchemy import create_engine

from ticket_triage.config import get_port, normalize_database_url, seed_on_start

_NEON = (
    "postgresql://demo:demo@ep-example.us-east-2.aws.neon.tech/neondb?sslmode=require"
)


def test_neon_url_uses_psycopg_and_keeps_sslmode() -> None:
    normalized = normalize_database_url(_NEON)
    assert normalized == (
        "postgresql+psycopg://demo:demo@ep-example.us-east-2.aws.neon.tech/neondb"
        "?sslmode=require"
    )
    engine = create_engine(normalized)
    try:
        _args, kwargs = engine.dialect.create_connect_args(engine.url)
    finally:
        engine.dispose()
    assert kwargs["sslmode"] == "require"
    assert kwargs["host"] == "ep-example.us-east-2.aws.neon.tech"
    assert kwargs["dbname"] == "neondb"
    assert kwargs["user"] == "demo"


def test_postgres_scheme_is_rewritten() -> None:
    normalized = normalize_database_url(
        "postgres://ticket:ticket@localhost:5432/ticket_triage"
    )
    assert normalized.startswith("postgresql+psycopg://")


def test_psycopg_url_is_unchanged() -> None:
    url = "postgresql+psycopg://ticket:ticket@localhost/ticket_triage"
    assert normalize_database_url(url) == url


def test_port_defaults_to_8000(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("PORT", raising=False)
    assert get_port() == 8000


def test_port_reads_render_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "10000")
    assert get_port() == 10000


def test_port_rejects_words(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PORT", "http")
    with pytest.raises(RuntimeError, match="integer"):
        get_port()


def test_seed_on_start_defaults_off(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SEED_ON_START", raising=False)
    assert seed_on_start() is False


@pytest.mark.parametrize("raw", ["", "false", "0", "no", "off"])
def test_seed_on_start_rejects_other_values(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("SEED_ON_START", raw)
    assert seed_on_start() is False


@pytest.mark.parametrize("raw", ["true", "TRUE", "1", "yes", "on", " true "])
def test_seed_on_start_accepts_explicit_values(
    monkeypatch: pytest.MonkeyPatch, raw: str
) -> None:
    monkeypatch.setenv("SEED_ON_START", raw)
    assert seed_on_start() is True
