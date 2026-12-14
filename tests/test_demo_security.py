"""Demo lock, demo reset, login rate limit, signing key, and response headers."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from starlette.requests import Request

from ticket_triage.config import validate_secret_key
from ticket_triage.demo import DEMO_TICKET_LIMIT, reset_demo_data
from ticket_triage.main import app
from ticket_triage.models import Ticket, TicketStatus, User, UserRole
from ticket_triage.rate_limit import (
    LOGIN_LIMIT,
    LoginLimiter,
    client_address,
    login_limiter,
)
from ticket_triage.security import hash_password
from ticket_triage.seed import DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD

pytestmark = pytest.mark.uses_database


@pytest.fixture
def client(_isolate_ticket_tests: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def _admin_token(client: TestClient) -> str:
    response = client.post(
        "/auth/token",
        data={"username": DEV_ADMIN_EMAIL, "password": DEV_ADMIN_PASSWORD},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert isinstance(token, str)
    return token


def test_demo_mode_blocks_user_creation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    token = _admin_token(client)

    created = client.post(
        "/users",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "email": "extra.admin@example.com",
            "password": "another-dev-password",
            "role": "admin",
        },
    )

    assert created.status_code == 403
    assert created.json()["detail"] == (
        "The public demo does not create or change user accounts."
    )


def test_demo_mode_caps_tickets(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr("ticket_triage.routes.DEMO_TICKET_LIMIT", 1)
    token = _admin_token(client)
    body = {
        "title": "One ticket",
        "description": "The printer is jammed.",
        "customer_email": "alex.morgan@example.com",
    }
    headers = {"Authorization": f"Bearer {token}"}

    first = client.post("/tickets", headers=headers, json=body)
    second = client.post("/tickets", headers=headers, json=body)

    assert first.status_code == 201
    assert second.status_code == 403
    assert "at most 1 tickets" in second.json()["detail"]
    assert DEMO_TICKET_LIMIT == 200


def test_reset_restores_seed_and_removes_extras(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    with Session(engine) as session:
        session.add(
            User(
                email="extra.admin@example.com",
                hashed_password=hash_password("another-dev-password"),
                role=UserRole.admin,
                is_active=True,
            )
        )
        session.add(
            Ticket(
                title="Keep me",
                description="This row should not survive a demo reset.",
                customer_email="someone@example.com",
                status=TicketStatus.open,
            )
        )
        session.commit()
        assert reset_demo_data(session) is True

    with Session(engine) as session:
        emails = set(session.scalars(select(User.email)))
        titles = set(session.scalars(select(Ticket.title)))
        assert emails == {"admin@example.com", "agent@example.com"}
        assert "Keep me" not in titles
        assert session.scalar(select(func.count()).select_from(Ticket)) == 5
        assert "Cannot sign in" in titles


def test_reset_does_nothing_when_demo_mode_is_off(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DEMO_MODE", raising=False)
    with Session(engine) as session:
        session.add(
            Ticket(
                title="Keep me",
                description="Demo mode is off, so this row stays.",
                customer_email="someone@example.com",
                status=TicketStatus.open,
            )
        )
        session.commit()
        assert reset_demo_data(session) is False
        remaining = session.scalar(
            select(Ticket.title).where(Ticket.title == "Keep me")
        )
        assert remaining == "Keep me"


def test_login_rate_limit_returns_429(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("TRUST_PROXY", "true")
    headers = {"X-Forwarded-For": "203.0.113.10, 10.0.0.8"}
    last = None
    for _ in range(LOGIN_LIMIT):
        last = client.post(
            "/auth/token",
            data={"username": "nobody@example.com", "password": "nope-password"},
            headers=headers,
        )
        assert last.status_code == 401
    blocked = client.post(
        "/auth/token",
        data={"username": "nobody@example.com", "password": "nope-password"},
        headers=headers,
    )
    other_client = client.post(
        "/auth/token",
        data={"username": "nobody@example.com", "password": "nope-password"},
        headers={"X-Forwarded-For": "203.0.113.11"},
    )

    assert blocked.status_code == 429
    assert blocked.headers["retry-after"]
    assert blocked.json()["detail"] == "Too many login attempts. Try again later."
    assert other_client.status_code == 401
    login_limiter.reset()


def _request(headers: list[tuple[bytes, bytes]]) -> Request:
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/auth/token",
        "raw_path": b"/auth/token",
        "query_string": b"",
        "headers": headers,
        "client": ("10.0.0.1", 443),
        "server": ("test", 443),
    }
    return Request(scope)


def test_expired_login_buckets_are_removed() -> None:
    limiter = LoginLimiter(limit=2, window_seconds=60)
    assert limiter.check("old", now=0) is None
    assert limiter.check("fresh", now=61) is None
    assert "old" not in limiter._hits
    assert list(limiter._hits) == ["fresh"]


def test_expired_attempts_in_an_active_bucket_do_not_count() -> None:
    limiter = LoginLimiter(limit=10, window_seconds=60)
    assert limiter.check("client", now=0) is None
    for _ in range(9):
        assert limiter.check("client", now=59) is None
    assert limiter.check("client", now=61) is None
    assert limiter._hits["client"].count(0) == 0
    assert len(limiter._hits["client"]) == 10


def test_forwarded_headers_do_not_reset_the_limit_without_trust_proxy(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    for _ in range(LOGIN_LIMIT):
        response = client.post(
            "/auth/token",
            data={"username": "nobody@example.com", "password": "nope-password"},
        )
        assert response.status_code == 401
    blocked = client.post(
        "/auth/token",
        data={"username": "nobody@example.com", "password": "nope-password"},
        headers={
            "X-Forwarded-For": "203.0.113.99",
            "CF-Connecting-IP": "203.0.113.100",
        },
    )
    assert blocked.status_code == 429


def test_client_address_uses_the_socket_peer_unless_the_proxy_is_trusted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("TRUST_PROXY", raising=False)
    forwarded = _request([(b"x-forwarded-for", b"203.0.113.10, 10.0.0.8")])
    assert client_address(forwarded) == "10.0.0.1"


def test_client_address_prefers_cloudflare_then_first_forwarded_hop(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TRUST_PROXY", "true")
    forwarded = _request([(b"x-forwarded-for", b"203.0.113.10, 10.0.0.8")])
    cloudflare = _request(
        [
            (b"x-forwarded-for", b"198.51.100.4"),
            (b"cf-connecting-ip", b"203.0.113.50"),
        ]
    )
    assert client_address(forwarded) == "203.0.113.10"
    assert client_address(cloudflare) == "203.0.113.50"


def test_weak_secret_key_is_refused_outside_dev_and_test(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SECRET_KEY", "short-key")
    with pytest.raises(RuntimeError, match="32 characters"):
        validate_secret_key()

    monkeypatch.setenv("SECRET_KEY", "dev-only-change-me-not-a-real-secret")
    with pytest.raises(RuntimeError, match="placeholder"):
        validate_secret_key()

    monkeypatch.setenv("APP_ENV", "dev")
    validate_secret_key()
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SECRET_KEY", "short-key")
    validate_secret_key()


def test_security_headers_on_api_and_docs(client: TestClient) -> None:
    health = client.get("/health")
    docs = client.get("/docs")

    assert health.headers["strict-transport-security"] == "max-age=31536000"
    assert health.headers["x-content-type-options"] == "nosniff"
    assert health.headers["x-frame-options"] == "DENY"
    assert health.headers["referrer-policy"] == "no-referrer"
    assert "camera=()" in health.headers["permissions-policy"]
    assert health.headers["content-security-policy"] == (
        "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    )
    assert docs.headers["content-security-policy"] == (
        "default-src 'none'; "
        "script-src https://cdn.jsdelivr.net 'unsafe-inline'; "
        "style-src https://cdn.jsdelivr.net 'unsafe-inline'; "
        "img-src https://fastapi.tiangolo.com data:; "
        "connect-src 'self'; "
        "frame-ancestors 'none'; "
        "base-uri 'none'"
    )
    assert docs.headers["x-content-type-options"] == "nosniff"
