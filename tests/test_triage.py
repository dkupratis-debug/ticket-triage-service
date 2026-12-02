"""Table-driven tests for the triage rules. They do not use a database."""

import pytest

from ticket_triage.seed import SAMPLES
from ticket_triage.triage import TicketCategory, triage

_PRIORITY_CASES = [
    ("Records gone", "All invoices disappeared.", "low", "urgent", "data_loss"),
    ("Problem", "We deleted customer records.", None, "urgent", "data_loss"),
    ("Search box", "The search box has a SQL injection.", None, "urgent", "security"),
    (
        "Question",
        "Where is the security setting for the avatar?",
        None,
        "normal",
        "default",
    ),
    ("Down", "Production is down for every workspace.", None, "urgent", "total_outage"),
    (
        "Save failed",
        "POST /notes returned status 500.",
        None,
        "high",
        "http_500_or_crash",
    ),
    (
        "CSV export hangs",
        "Clicked export and the page hangs.",
        None,
        "high",
        "core_action_blocked",
    ),
    ("Export", f"{'word ' * 80}times out", None, "normal", "default"),
    ("Typo", "The wording on the button is wrong.", "urgent", "low", "cosmetic"),
    (
        "Something odd",
        "The inbox feels different today.",
        "critical",
        "high",
        "stated_urgent",
    ),
    ("Slow search", "Search feels slower.", "low", "low", "stated_low"),
    (
        "Avatar",
        "Sometimes the avatar fails to load. There is a workaround.",
        None,
        "normal",
        "intermittent",
    ),
    (
        "Search",
        "Searching notes feels slower than last week.",
        None,
        "normal",
        "default",
    ),
]

_CATEGORY_CASES = [
    ("Invoice", "April's invoice charges tax for the wrong state.", "billing"),
    ("Cannot sign in", "The sign-in page enters a login loop.", "account"),
    ("Upload", "The upload never finishes. The page shows error 500.", "bug"),
    ("App crash", "The editor closes on startup.", "bug"),
    ("Tracking", "How do I find the tracking number?", "how-to"),
    ("Footer", "The wording in the footer uses the wrong colour.", "other"),
]


@pytest.mark.parametrize(
    ("title", "description", "stated", "priority", "rule"),
    _PRIORITY_CASES,
)
def test_priority_rules(
    title: str,
    description: str,
    stated: str | None,
    priority: str,
    rule: str,
) -> None:
    decision = triage(title, description, stated)
    assert decision.priority.value == priority
    assert decision.priority_rule == rule
    assert rule in decision.reason


def test_cosmetic_reason_mentions_the_stated_urgent_priority() -> None:
    decision = triage("Typo", "The wording on the button is wrong.", "urgent")
    assert "urgent" in decision.reason
    assert "cosmetic" in decision.reason


def test_stated_critical_stays_high_rather_than_urgent() -> None:
    decision = triage("Something odd", "The inbox feels different today.", "critical")
    assert "rather than urgent" in decision.reason


@pytest.mark.parametrize(("title", "description", "category"), _CATEGORY_CASES)
def test_category_rules(title: str, description: str, category: str) -> None:
    decision = triage(title, description)
    assert decision.category.value == category
    assert decision.category.value in decision.reason


def test_singular_crash_is_a_bug_and_high_priority() -> None:
    decision = triage("App crash", "The editor closes on startup.")
    assert decision.category.value == "bug"
    assert decision.priority.value == "high"
    assert decision.priority_rule == "http_500_or_crash"


def test_seed_samples_cover_every_category() -> None:
    found = {triage(sample.title, sample.description).category for sample in SAMPLES}
    assert found == set(TicketCategory)
