"""Keep submitted values out of SQLAlchemy's statement diagnostics."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import StatementError

from ticket_triage import db


def test_engine_hides_values_bound_to_a_failed_statement(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(db, "_engine", None)
    monkeypatch.setattr(db, "get_database_url", lambda: "sqlite+pysqlite://")
    engine = db.get_engine()
    fictional_note = "fictional ticket detail for this test"
    try:
        with engine.connect() as connection, pytest.raises(StatementError) as failure:
            connection.execute(
                text("SELECT :note FROM missing_test_table"), {"note": fictional_note}
            )
        assert engine.hide_parameters
        assert fictional_note not in str(failure.value)
    finally:
        engine.dispose()
