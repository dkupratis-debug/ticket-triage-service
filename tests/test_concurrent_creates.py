"""Database races at ticket caps and user-email uniqueness boundaries.

These tests use the existing isolated PostgreSQL test database. A short
server-side lock timeout observes contention deterministically; no stress
loops, sleeps, production connections, or shared application database.
"""

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import func, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from ticket_triage import routes, users
from ticket_triage.main import app
from ticket_triage.models import Ticket, User
from ticket_triage.seed import DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD

pytestmark = pytest.mark.uses_database

_TICKET = {
    "title": "Fictional printer question",
    "description": "A fictional printer needs paper.",
    "customer_email": "fixture@example.com",
}


@pytest.fixture
def client(_isolate_ticket_tests: None) -> Iterator[TestClient]:
    # A genuine unexpected database failure must be an HTTP 500, not a
    # Python exception that skips the API's response-contract assertion.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def admin_headers(client: TestClient) -> dict[str, str]:
    response = client.post(
        "/auth/token",
        data={"username": DEV_ADMIN_EMAIL, "password": DEV_ADMIN_PASSWORD},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize("completion", ["commit", "rollback"])
def test_demo_cap_serializes_count_and_insert_until_transaction_finishes(
    engine: Engine, monkeypatch: pytest.MonkeyPatch, completion: str
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr(routes, "DEMO_TICKET_LIMIT", 1)

    with Session(engine) as first, Session(engine) as second:
        # Keep two independent connections and transactions open. The first
        # owns the final slot but has not made its insertion visible yet.
        first_pid = first.scalar(text("SELECT pg_backend_pid()"))
        second_pid = second.scalar(text("SELECT pg_backend_pid()"))
        assert first_pid != second_pid
        routes._reject_demo_ticket_overflow(first)
        first.add(Ticket(**_TICKET))
        first.flush()

        second.execute(text("SET LOCAL lock_timeout = '300ms'"))
        with pytest.raises(OperationalError) as blocked:
            routes._reject_demo_ticket_overflow(second)
        assert getattr(blocked.value.orig, "sqlstate", None) == "55P03"
        # PostgreSQL marks the timed-out transaction failed. Recover it
        # before checking that commit/rollback releases the first permit.
        second.rollback()

        if completion == "commit":
            first.commit()
            with pytest.raises(HTTPException) as full:
                routes._reject_demo_ticket_overflow(second)
            assert full.value.status_code == 403
            assert "at most 1 tickets" in str(full.value.detail)
        else:
            first.rollback()
            routes._reject_demo_ticket_overflow(second)
            second.add(Ticket(**_TICKET))
            second.commit()

    with Session(engine) as verification:
        assert verification.scalar(select(func.count()).select_from(Ticket)) == 1


def test_simultaneous_demo_ticket_creates_share_the_final_slot(
    client: TestClient,
    admin_headers: dict[str, str],
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_MODE", "true")
    monkeypatch.setattr(routes, "DEMO_TICKET_LIMIT", 1)
    start_together = Barrier(2, timeout=10)
    original_guard = routes._reject_demo_ticket_overflow
    backend_pids: list[int] = []

    def synchronize_before_guard(session: Session) -> None:
        pid = session.scalar(text("SELECT pg_backend_pid()"))
        assert isinstance(pid, int)
        backend_pids.append(pid)
        # Both HTTP requests are active in independent transactions before
        # either acquires the guard's lock. Never wait after acquiring it.
        start_together.wait()
        original_guard(session)

    monkeypatch.setattr(
        routes, "_reject_demo_ticket_overflow", synchronize_before_guard
    )

    def create_ticket() -> tuple[int, object]:
        response = client.post("/tickets", headers=admin_headers, json=_TICKET)
        response_body = (
            response.json() if response.status_code in (201, 403) else response.text
        )
        return response.status_code, response_body

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(create_ticket)
        second = workers.submit(create_ticket)
        responses = [first.result(timeout=15), second.result(timeout=15)]

    assert len(set(backend_pids)) == 2
    assert sorted(status for status, _ in responses) == [201, 403]
    rejected = next(body for status, body in responses if status == 403)
    assert isinstance(rejected, dict)
    assert "at most 1 tickets" in rejected["detail"]
    with Session(engine) as verification:
        assert verification.scalar(select(func.count()).select_from(Ticket)) == 1


def test_non_demo_creation_is_not_limited_by_demo_cap(
    client: TestClient,
    admin_headers: dict[str, str],
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_MODE", "false")
    monkeypatch.setattr(routes, "DEMO_TICKET_LIMIT", 1)
    first = client.post("/tickets", headers=admin_headers, json=_TICKET)
    second = client.post("/tickets", headers=admin_headers, json=_TICKET)
    assert first.status_code == second.status_code == 201
    with Session(engine) as verification:
        assert verification.scalar(select(func.count()).select_from(Ticket)) == 2


def test_simultaneous_duplicate_user_create_returns_conflict(
    client: TestClient,
    admin_headers: dict[str, str],
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_MODE", "false")
    email = "concurrent-user@example.com"
    body = {"email": email, "password": "fictional-test-password", "role": "agent"}
    reached_after_precheck = Barrier(2, timeout=10)
    original_hash = users.hash_password

    def synchronize_after_precheck(password: str) -> str:
        # Hashing happens after the real email lookup. Both requests must
        # observe no user before either can attempt its INSERT. The actual
        # password implementation still runs, unchanged, for each request.
        reached_after_precheck.wait()
        return original_hash(password)

    monkeypatch.setattr(users, "hash_password", synchronize_after_precheck)

    def create_user() -> tuple[int, object]:
        response = client.post("/users", headers=admin_headers, json=body)
        response_body = (
            response.json()
            if response.is_success or response.status_code == 409
            else response.text
        )
        return response.status_code, response_body

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(create_user)
        second = workers.submit(create_user)
        responses = [first.result(timeout=15), second.result(timeout=15)]

    assert sorted(status for status, _ in responses) == [201, 409]
    conflict = next(body for status, body in responses if status == 409)
    assert conflict == {"detail": "A user with this email already exists"}
    with Session(engine) as verification:
        assert (
            verification.scalar(
                select(func.count()).select_from(User).where(User.email == email)
            )
            == 1
        )


def test_unrelated_integrity_failure_is_not_reported_as_duplicate_email(
    client: TestClient,
    admin_headers: dict[str, str],
    engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("DEMO_MODE", "false")
    # Trigger a real NOT NULL violation at commit without changing the
    # schema. This is deliberately not the email uniqueness constraint.
    monkeypatch.setattr(users, "hash_password", lambda _password: None)
    email = "invalid-hash-fixture@example.com"
    response = client.post(
        "/users",
        headers=admin_headers,
        json={"email": email, "password": "fictional-test-password"},
    )
    assert response.status_code == 500
    assert "already exists" not in response.text
    with Session(engine) as verification:
        assert (
            verification.scalar(
                select(func.count()).select_from(User).where(User.email == email)
            )
            == 0
        )
