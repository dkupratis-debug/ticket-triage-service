"""API tests for tickets.

Requests go through the test database ``ticket_triage_test``, not the
database named in ``DATABASE_URL``.
"""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.engine import Engine, make_url

from ticket_triage.config import normalize_database_url
from ticket_triage.main import app
from ticket_triage.seed import DEV_AGENT_EMAIL, DEV_AGENT_PASSWORD

pytestmark = pytest.mark.uses_database


@pytest.fixture
def client(_isolate_ticket_tests: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        response = test_client.post(
            "/auth/token",
            data={"username": DEV_AGENT_EMAIL, "password": DEV_AGENT_PASSWORD},
        )
        assert response.status_code == 200, response.text
        token = response.json()["access_token"]
        test_client.headers["Authorization"] = f"Bearer {token}"
        yield test_client


def _payload(**overrides: object) -> dict[str, object]:
    body: dict[str, object] = {
        "title": "Printer jam on floor 3",
        "description": "The shared printer on floor 3 stops halfway through a job.",
        "customer_email": "alex.morgan@example.com",
    }
    body.update(overrides)
    return body


def test_ticket_tests_use_a_separate_database(engine: Engine) -> None:
    configured = os.environ.get("DATABASE_URL")
    assert configured is not None
    application_database = make_url(normalize_database_url(configured)).database
    assert engine.url.database == "ticket_triage_test"
    assert application_database != "ticket_triage_test"


def test_create_ticket_defaults_status_and_triage_fields(client: TestClient) -> None:
    response = client.post("/tickets", json=_payload())

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Printer jam on floor 3"
    assert body["customer_email"] == "alex.morgan@example.com"
    assert body["status"] == "open"
    assert body["priority"] == "normal"
    assert body["stated_priority"] is None
    assert body["category"] == "other"
    assert body["triage_overridden"] is False
    assert "Category is other" in body["triage_reason"]
    assert isinstance(body["id"], int)
    assert body["created_at"]
    assert body["updated_at"]


def test_create_rejects_invalid_bodies(client: TestClient) -> None:
    missing = client.post("/tickets", json={"title": "Missing the rest"})
    blank = client.post("/tickets", json=_payload(title="   "))
    bad_email = client.post("/tickets", json=_payload(customer_email="not-an-email"))
    unknown = client.post("/tickets", json=_payload(queue="billing"))

    assert missing.status_code == 422
    assert blank.status_code == 422
    assert bad_email.status_code == 422
    assert unknown.status_code == 422


def test_list_filters_by_status_and_pages(client: TestClient) -> None:
    assert client.get("/tickets").json() == []

    first = client.post("/tickets", json=_payload(title="First")).json()
    second = client.post(
        "/tickets",
        json=_payload(title="Second", status="in_progress"),
    ).json()
    third = client.post(
        "/tickets",
        json=_payload(title="Third", status="resolved"),
    ).json()

    open_only = client.get("/tickets", params={"status": "open"})
    page = client.get("/tickets", params={"limit": 2, "offset": 0})
    next_page = client.get("/tickets", params={"limit": 2, "offset": 2})
    past_end = client.get("/tickets", params={"offset": 10})
    bad_status = client.get("/tickets", params={"status": "done"})
    bad_limit = client.get("/tickets", params={"limit": 0})

    assert [item["id"] for item in open_only.json()] == [first["id"]]
    assert [item["id"] for item in page.json()] == [third["id"], second["id"]]
    assert [item["id"] for item in next_page.json()] == [first["id"]]
    assert past_end.json() == []
    assert bad_status.status_code == 422
    assert bad_limit.status_code == 422


def test_list_filters_by_category_and_priority(client: TestClient) -> None:
    billing = client.post(
        "/tickets",
        json=_payload(
            title="Invoice",
            description="April's invoice charges tax for the wrong state.",
        ),
    ).json()
    client.post(
        "/tickets",
        json=_payload(
            title="Footer",
            description="The wording in the footer uses the wrong colour.",
        ),
    )

    listed = client.get(
        "/tickets",
        params={"category": "billing", "priority": "normal"},
    )

    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [billing["id"]]


def test_create_stores_stated_priority_when_triage_outranks_it(
    client: TestClient,
) -> None:
    """A submitted priority is stored even when a content rule replaces it."""
    created = client.post(
        "/tickets",
        json=_payload(
            title="Typo",
            description="The wording on the button is wrong.",
            priority="urgent",
        ),
    )

    assert created.status_code == 201
    body = created.json()
    assert body["stated_priority"] == "urgent"
    assert body["priority"] == "low"
    assert "cosmetic" in body["triage_reason"]

    ticket_id = body["id"]
    fetched = client.get(f"/tickets/{ticket_id}")
    assert fetched.status_code == 200
    assert fetched.json()["stated_priority"] == "urgent"
    assert fetched.json()["priority"] == "low"

    listed = client.get("/tickets")
    assert listed.status_code == 200
    assert listed.json()[0]["stated_priority"] == "urgent"

    patched = client.patch(f"/tickets/{ticket_id}", json={"priority": "high"})
    assert patched.status_code == 200
    assert patched.json()["priority"] == "high"
    assert patched.json()["stated_priority"] == "urgent"

    kept = client.post(f"/tickets/{ticket_id}/retriage")
    assert kept.status_code == 200
    assert kept.json()["priority"] == "high"
    assert kept.json()["stated_priority"] == "urgent"


def test_get_ticket_and_missing(client: TestClient) -> None:
    created = client.post("/tickets", json=_payload()).json()

    found = client.get(f"/tickets/{created['id']}")
    missing = client.get("/tickets/999999")
    not_an_id = client.get("/tickets/abc")

    assert found.status_code == 200
    assert found.json()["id"] == created["id"]
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Ticket not found"}
    assert not_an_id.status_code == 422


def test_patch_status_and_manual_priority_override(client: TestClient) -> None:
    created = client.post("/tickets", json=_payload()).json()

    patched = client.patch(
        f"/tickets/{created['id']}",
        json={"status": "resolved", "priority": "low"},
    )
    missing = client.patch("/tickets/999999", json={"status": "closed"})
    null_title = client.patch(f"/tickets/{created['id']}", json={"title": None})
    bad_category = client.patch(
        f"/tickets/{created['id']}",
        json={"category": "access"},
    )

    assert patched.status_code == 200
    body = patched.json()
    assert body["status"] == "resolved"
    assert body["priority"] == "low"
    assert body["category"] == created["category"]
    assert body["triage_overridden"] is True
    assert body["triage_reason"].startswith("Manual override.")
    assert body["title"] == created["title"]
    assert body["updated_at"] >= created["updated_at"]
    assert missing.status_code == 404
    assert missing.json() == {"detail": "Ticket not found"}
    assert null_title.status_code == 422
    assert bad_category.status_code == 422


def test_retriage_updates_text_and_keeps_a_manual_override(client: TestClient) -> None:
    created = client.post("/tickets", json=_payload()).json()
    edited = client.patch(
        f"/tickets/{created['id']}",
        json={"description": "All invoices disappeared from the account."},
    )
    assert edited.status_code == 200
    assert edited.json()["priority"] == created["priority"]

    retriaged = client.post(f"/tickets/{created['id']}/retriage")
    assert retriaged.status_code == 200
    assert retriaged.json()["priority"] == "urgent"
    assert retriaged.json()["category"] == "billing"
    assert retriaged.json()["triage_overridden"] is False

    locked = client.patch(
        f"/tickets/{created['id']}",
        json={"priority": "low", "category": "how-to"},
    )
    assert locked.json()["triage_overridden"] is True
    kept = client.post(f"/tickets/{created['id']}/retriage")
    assert kept.status_code == 200
    assert kept.json()["priority"] == "low"
    assert kept.json()["category"] == "how-to"
    assert kept.json()["triage_reason"] == locked.json()["triage_reason"]
    assert kept.json()["updated_at"] == locked.json()["updated_at"]
    assert client.post("/tickets/999999/retriage").status_code == 404
