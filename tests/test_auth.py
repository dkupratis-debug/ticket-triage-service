"""Login, token, and role tests. They use ``ticket_triage_test``."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from ticket_triage.config import get_secret_key
from ticket_triage.main import app
from ticket_triage.models import User
from ticket_triage.seed import (
    DEV_ADMIN_EMAIL,
    DEV_ADMIN_PASSWORD,
    DEV_AGENT_EMAIL,
    DEV_AGENT_PASSWORD,
)

pytestmark = pytest.mark.uses_database


def _login(client: TestClient, email: str, password: str) -> Any:
    return client.post("/auth/token", data={"username": email, "password": password})


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client(_isolate_ticket_tests: None) -> Any:
    with TestClient(app) as test_client:
        yield test_client


def test_login_success_and_me(client: TestClient) -> None:
    response = _login(client, DEV_AGENT_EMAIL, DEV_AGENT_PASSWORD)

    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["Pragma"] == "no-cache"
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert "password" not in body

    me = client.get("/auth/me", headers=_bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == DEV_AGENT_EMAIL
    assert me.json()["role"] == "agent"
    assert "hashed_password" not in me.json()
    assert "password" not in me.json()


def test_login_rejects_unknown_email_and_bad_password(client: TestClient) -> None:
    unknown = _login(client, "nobody@example.com", DEV_AGENT_PASSWORD)
    wrong = _login(client, DEV_AGENT_EMAIL, "not-the-password")

    assert unknown.status_code == 401
    assert wrong.status_code == 401
    assert unknown.json()["detail"] == "Incorrect email or password"
    assert wrong.json()["detail"] == unknown.json()["detail"]


def test_created_password_keeps_surrounding_spaces(client: TestClient) -> None:
    token = _login(client, DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD).json()["access_token"]
    created = client.post(
        "/users",
        headers=_bearer(token),
        json={
            "email": " spaced.user@example.com ",
            "password": "  dev-password  ",
            "role": "agent",
        },
    )

    kept = _login(client, "spaced.user@example.com", "  dev-password  ")
    stripped = _login(client, "spaced.user@example.com", "dev-password")

    assert created.status_code == 201
    assert created.json()["email"] == "spaced.user@example.com"
    assert kept.status_code == 200
    assert stripped.status_code == 401


def test_inactive_user_cannot_log_in(client: TestClient, engine: Engine) -> None:
    with Session(engine) as session:
        user = session.scalar(select(User).where(User.email == DEV_AGENT_EMAIL))
        assert user is not None
        user.is_active = False
        session.commit()

    response = _login(client, DEV_AGENT_EMAIL, DEV_AGENT_PASSWORD)
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_invalid_and_expired_tokens_are_rejected(client: TestClient) -> None:
    missing = client.get("/tickets")
    invalid = client.get("/tickets", headers=_bearer("not-a-token"))
    expired_token = jwt.encode(
        {
            "sub": DEV_AGENT_EMAIL,
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        get_secret_key(),
        algorithm="HS256",
    )
    expired = client.get("/tickets", headers=_bearer(expired_token))

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert invalid.json()["detail"] == "Could not validate credentials"
    assert expired.status_code == 401
    assert expired.json()["detail"] == "Token has expired"


def test_agent_cannot_manage_users_or_close_tickets(client: TestClient) -> None:
    token = _login(client, DEV_AGENT_EMAIL, DEV_AGENT_PASSWORD).json()["access_token"]
    headers = _bearer(token)

    listed = client.get("/users", headers=headers)
    created = client.post(
        "/users",
        headers=headers,
        json={
            "email": "new.agent@example.com",
            "password": "another-dev-password",
            "role": "agent",
        },
    )
    closed = client.post(
        "/tickets",
        headers=headers,
        json={
            "title": "Already done",
            "description": "Nothing to see here.",
            "customer_email": "pat.lee@example.com",
            "status": "closed",
        },
    )

    opened = client.post(
        "/tickets",
        headers=headers,
        json={
            "title": "Printer jam on floor 3",
            "description": "The shared printer stops halfway through a job.",
            "customer_email": "pat.lee@example.com",
        },
    )
    still_open = client.patch(
        f"/tickets/{opened.json()['id']}",
        headers=headers,
        json={"status": "closed"},
    )

    assert listed.status_code == 403
    assert created.status_code == 403
    assert closed.status_code == 403
    assert closed.json()["detail"] == "Only an admin can close a ticket"
    assert opened.status_code == 201
    assert still_open.status_code == 403
    assert (
        client.get(f"/tickets/{opened.json()['id']}", headers=headers).json()["status"]
        == "open"
    )


def test_admin_can_add_users_and_close_tickets(client: TestClient) -> None:
    token = _login(client, DEV_ADMIN_EMAIL, DEV_ADMIN_PASSWORD).json()["access_token"]
    headers = _bearer(token)

    created_user = client.post(
        "/users",
        headers=headers,
        json={
            "email": "new.agent@example.com",
            "password": "another-dev-password",
            "role": "agent",
        },
    )
    duplicate = client.post(
        "/users",
        headers=headers,
        json={
            "email": "new.agent@example.com",
            "password": "another-dev-password",
            "role": "agent",
        },
    )
    users = client.get("/users", headers=headers)
    ticket = client.post(
        "/tickets",
        headers=headers,
        json={
            "title": "Already done",
            "description": "Nothing to see here.",
            "customer_email": "pat.lee@example.com",
            "status": "closed",
        },
    )

    assert created_user.status_code == 201
    assert "password" not in created_user.json()
    assert "hashed_password" not in created_user.json()
    assert duplicate.status_code == 409
    emails = {row["email"] for row in users.json()}
    assert DEV_ADMIN_EMAIL in emails
    assert "new.agent@example.com" in emails
    assert all(
        "hashed_password" not in row and "password" not in row for row in users.json()
    )
    assert ticket.status_code == 201
    assert ticket.json()["status"] == "closed"
