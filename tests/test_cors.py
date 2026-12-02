"""CORS origin parsing. These tests do not use a database."""

import pytest

from ticket_triage.config import get_cors_origins


def test_default_origin_is_the_vite_dev_server(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    assert get_cors_origins() == ["http://localhost:5173"]


def test_origins_are_split_and_trimmed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:8080, http://localhost:5173")
    assert get_cors_origins() == ["http://localhost:8080", "http://localhost:5173"]


def test_wildcard_origin_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(RuntimeError, match="not \\*"):
        get_cors_origins()
