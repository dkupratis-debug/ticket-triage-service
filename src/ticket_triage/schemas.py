"""Request and response bodies."""

from datetime import datetime
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    field_validator,
    model_validator,
)

from ticket_triage.models import TicketStatus, UserRole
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
    stated_priority: str | None = Field(
        default=None,
        description=(
            "Priority the customer submitted on create. "
            "Null when the request omitted it. Independent of the triaged priority."
        ),
    )
    category: str | None
    triage_reason: str | None
    triage_overridden: bool
    created_at: datetime
    updated_at: datetime


class Token(BaseModel):
    """OAuth2 access-token response. The password is never included."""

    access_token: str
    token_type: str


class UserCreate(BaseModel):
    """Fields an admin sends to add a user. The password is hashed before storage.

    Email whitespace is removed. Password whitespace is kept, because login
    checks the password exactly as it was typed.
    """

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(max_length=320)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole = UserRole.agent

    @field_validator("email", mode="before")
    @classmethod
    def strip_email(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip()
        return value


class UserRead(BaseModel):
    """A user as returned by the API. The password hash is not included."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    role: UserRole
    is_active: bool
