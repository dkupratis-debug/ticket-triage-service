"""Rule-based triage. Pure functions: no database and no network.

Priority rules are adapted from support-qa-toolkit (``sqt.severity``).
The first matching rule wins. A content rule outranks a priority the
customer stated. Levels there are critical, high, medium, and low; here
those are urgent, high, normal, and low.

Category rules are keyword checks for this service. They also take the
first match. ``other`` is the fallback.

To add a rule, insert it in the order it should be considered: a
``_CategoryRule`` in ``_CATEGORY_RULES``, or a check in ``_priority``
before the default. Then add a row to the table-driven tests.
"""

import re
from dataclasses import dataclass
from enum import StrEnum


class TicketPriority(StrEnum):
    low = "low"
    normal = "normal"
    high = "high"
    urgent = "urgent"


class TicketCategory(StrEnum):
    billing = "billing"
    bug = "bug"
    account = "account"
    how_to = "how-to"
    other = "other"


@dataclass(frozen=True)
class TriageDecision:
    """Category, priority, and the sentence a person can read to see why."""

    category: TicketCategory
    priority: TicketPriority
    reason: str
    category_rule: str
    priority_rule: str


@dataclass(frozen=True)
class _CategoryRule:
    name: str
    category: TicketCategory
    pattern: re.Pattern[str]


# Account and billing come before how-to and bug so "cannot sign in" stays
# an account ticket and "where is my invoice" stays billing.
_CATEGORY_RULES: tuple[_CategoryRule, ...] = (
    _CategoryRule(
        "billing",
        TicketCategory.billing,
        re.compile(
            r"\b(?:invoices?|billing|refunds?|subscriptions?|tax(?:es)?|charges?|payments?)\b",
            re.IGNORECASE,
        ),
    ),
    _CategoryRule(
        "account",
        TicketCategory.account,
        re.compile(
            r"\b(?:sign[- ]in|log(?:ging)? ?in|login|passwords?"
            r"|accounts?|reset links?)\b",
            re.IGNORECASE,
        ),
    ),
    _CategoryRule(
        "how_to",
        TicketCategory.how_to,
        re.compile(
            r"\b(?:how do i|how to|where is|where can i)\b",
            re.IGNORECASE,
        ),
    ),
    _CategoryRule(
        "bug",
        TicketCategory.bug,
        re.compile(
            r"\b(?:bugs?|crash(?:es|ed|ing)?|traceback|errors?"
            r"|exceptions?|cannot|can't|fails?|failed)\b",
            re.IGNORECASE,
        ),
    ),
)

_DATA_LOSS_RE = re.compile(
    r"\bdata loss\b"
    r"|\b(?:data|files|invoices|records|documents)\b.{0,48}\b"
    r"(?:deleted|wiped|erased|corrupted|disappeared|gone)\b"
    r"|\b(?:deleted|wiped|erased|corrupted)\b.{0,48}\b"
    r"(?:data|files|invoices|records|documents)\b",
    re.IGNORECASE | re.DOTALL,
)
_SECURITY_RE = re.compile(
    r"\b(?:xss|csrf|sql injection|account takeover|privilege escalation|"
    r"unauthorized access|security breach|credential leak)\b"
    r"|\b(?:password|token|api key)s?\b.{0,24}\b(?:exposed|leaked|logged)\b",
    re.IGNORECASE | re.DOTALL,
)
_OUTAGE_RE = re.compile(
    r"\b(?:site|app|application|service|production) (?:is )?down\b"
    r"|\bcomplete outage\b"
    r"|\ball (?:users|customers) (?:cannot|can't|are unable|unable)\b",
    re.IGNORECASE,
)
_CRASH_RE = re.compile(
    r"\b(?:crash(?:es|ed|ing)?|traceback|uncaught exception|internal server error)\b"
    r"|\b(?:status(?: code)?\s*500|http\s*500|500 error|error 500)\b",
    re.IGNORECASE,
)
_ACTION_RE = re.compile(
    r"\b(log(?:ging)? ?in|sign(?:ing)? in|sign-in|pay(?:ment|ing)?|checkout|"
    r"export(?:ing)?|download(?:ing)?|upload(?:ing)?|sav(?:e|ing)|delet(?:e|ing))\b",
    re.IGNORECASE,
)
_FAILURE_RE = re.compile(
    r"\b(cannot|can't|unable to|fails? to|failed to|hang(?:s|ing)?|hung|stuck|"
    r"spin(?:s|ner|ning)?|never (?:finishes|loads|downloads|stops)|"
    r"times? out|timed out|timeout|login loop|redirect loop)\b",
    re.IGNORECASE,
)
_COSMETIC_RE = re.compile(
    r"\b(typo|cosmetic|misaligned|alignment|wrong colou?r|pixel|wording|spelling)\b",
    re.IGNORECASE,
)
_INTERMITTENT_RE = re.compile(
    r"\b(workaround|sometimes|intermittent(?:ly)?|occasionally)\b",
    re.IGNORECASE,
)

_URGENT_PRIORITIES = {
    "urgent",
    "critical",
    "highest",
    "blocker",
    "p0",
    "sev-0",
    "sev0",
    "sev-1",
    "sev1",
    "high",
}
_NAMED_CRITICAL = {
    "critical",
    "urgent",
    "highest",
    "blocker",
    "p0",
    "sev-0",
    "sev0",
    "sev-1",
    "sev1",
}
_LOW_PRIORITIES = {"low", "minor", "trivial", "p3", "p4", "sev-3", "sev3", "lowest"}

# How far apart a core action and a failure word may be and still count.
_ACTION_WINDOW = 160


def triage(
    title: str,
    description: str,
    stated_priority: str | None = None,
) -> TriageDecision:
    """Classify ``title`` and ``description``.

    ``stated_priority`` is the priority the customer wrote, not the result.
    Content rules can outrank it. Retriage does not pass one, because this
    service does not store the original claim separately.
    """
    text = f"{title}\n{description}"
    category = _category(text)
    priority = _priority(text, stated_priority)
    return TriageDecision(
        category=category.category,
        priority=priority.priority,
        reason=f"{category.reason} {priority.reason}",
        category_rule=category.rule,
        priority_rule=priority.rule,
    )


@dataclass(frozen=True)
class _CategoryHit:
    category: TicketCategory
    rule: str
    reason: str


@dataclass(frozen=True)
class _PriorityHit:
    priority: TicketPriority
    rule: str
    reason: str


def _category(text: str) -> _CategoryHit:
    for rule in _CATEGORY_RULES:
        snippet = _first(rule.pattern, text)
        if snippet is not None:
            return _CategoryHit(
                rule.category,
                rule.name,
                f'Category {rule.category.value} ({rule.name}): matched "{snippet}".',
            )
    return _CategoryHit(
        TicketCategory.other,
        "other",
        "No billing, account, how-to, or bug keyword. Category is other.",
    )


def _priority(text: str, stated_priority: str | None) -> _PriorityHit:
    stated = _normalize_priority(stated_priority)

    snippet = _first(_DATA_LOSS_RE, text)
    if snippet:
        return _priority_hit(
            TicketPriority.urgent,
            "data_loss",
            f'Describes data being deleted, erased, corrupted, or gone ("{snippet}").',
        )

    snippet = _first(_SECURITY_RE, text)
    if snippet:
        return _priority_hit(
            TicketPriority.urgent,
            "security",
            f'Describes a security failure ("{snippet}").',
        )

    snippet = _first(_OUTAGE_RE, text)
    if snippet:
        return _priority_hit(
            TicketPriority.urgent,
            "total_outage",
            f'Describes a full outage ("{snippet}").',
        )

    snippet = _first(_CRASH_RE, text)
    if snippet:
        return _priority_hit(
            TicketPriority.high,
            "http_500_or_crash",
            f'Mentions a crash or an HTTP 500 ("{snippet}").',
        )

    paired = _action_and_failure(text)
    if paired is not None:
        action, failure = paired
        return _priority_hit(
            TicketPriority.high,
            "core_action_blocked",
            f"A core action ({action}) is paired with a failure ({failure}).",
        )

    snippet = _first(_COSMETIC_RE, text)
    if snippet:
        reason = f'Wording is cosmetic ("{snippet}").'
        if stated in _URGENT_PRIORITIES:
            reason += (
                f' Stated priority "{stated}" was not raised,'
                " because the wording is cosmetic."
            )
        return _priority_hit(TicketPriority.low, "cosmetic", reason)

    if stated in _URGENT_PRIORITIES:
        if stated in _NAMED_CRITICAL:
            reason = (
                f'Priority is "{stated}". No outage, data-loss, or security signal, '
                "so this is high rather than urgent."
            )
        else:
            reason = f'Priority is "{stated}", and no stronger content rule matched.'
        return _priority_hit(TicketPriority.high, "stated_urgent", reason)

    if stated in _LOW_PRIORITIES:
        return _priority_hit(
            TicketPriority.low,
            "stated_low",
            f'Priority is "{stated}", and the text has no higher-severity signal.',
        )

    snippet = _first(_INTERMITTENT_RE, text)
    if snippet:
        return _priority_hit(
            TicketPriority.normal,
            "intermittent",
            f'Described as intermittent or as having a workaround ("{snippet}"), '
            "with no stronger failure signal.",
        )

    return _priority_hit(
        TicketPriority.normal,
        "default",
        "No data-loss, security, outage, crash, blocked-workflow, or cosmetic signal. "
        "Defaulting to normal so the ticket stays in the queue.",
    )


def _priority_hit(priority: TicketPriority, rule: str, reason: str) -> _PriorityHit:
    return _PriorityHit(priority, rule, f"Priority {priority.value} ({rule}): {reason}")


def _normalize_priority(priority: str | None) -> str:
    if not priority:
        return ""
    return re.sub(r"\s+", " ", priority).strip().lower()


def _first(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text)
    if match is None:
        return None
    return re.sub(r"\s+", " ", match.group(0)).strip()


def _action_and_failure(text: str) -> tuple[str, str] | None:
    """Return the action and failure words when they land in one window."""
    for action in _ACTION_RE.finditer(text):
        start = max(0, action.start() - _ACTION_WINDOW)
        end = min(len(text), action.end() + _ACTION_WINDOW)
        failure = _FAILURE_RE.search(text[start:end])
        if failure is not None:
            return action.group(0), failure.group(0)
    return None
