"""Request and response bodies for the tickets API."""

from datetime import datetime
from typing import Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from ticket_triage.models import TicketStatus
from ticket_triage.triage import TicketCategory, TicketPriority


class TicketCreate(BaseModel):
    """Fields a client sends to open a ticket."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=200)
    description: str = Field(min_length=1, max_length=5000)
    customer_email: EmailStr = Field(max_length=320)
    status: TicketStatus = TicketStatus.open
    priority: TicketPriority | None = Field(
        default=None,
        description="Priority the customer stated. Content rules can outrank it.",
    )


class TicketUpdate(BaseModel):
    """Partial update. Omitted fields stay as they are.

    Setting priority or category is a manual override. Null is rejected.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, min_length=1, max_length=5000)
    customer_email: EmailStr | None = Field(default=None, max_length=320)
    status: TicketStatus | None = None
    priority: TicketPriority | None = None
    category: TicketCategory | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> Self:
        required = (
            "title",
            "description",
            "customer_email",
            "status",
            "priority",
            "category",
        )
        for name in required:
            if name in self.model_fields_set and getattr(self, name) is None:
                raise ValueError(f"{name} cannot be null")
        return self


class TicketRead(BaseModel):
    """Ticket as stored, including database-managed columns."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str
    customer_email: EmailStr
    status: TicketStatus
    priority: str | None
    category: str | None
    triage_reason: str | None
    triage_overridden: bool
    created_at: datetime
    updated_at: datetime
