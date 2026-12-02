"""HTTP application for the ticket triage service.

Tickets are stored in PostgreSQL. Later milestones add triage rules,
authentication, and the UI on this same app.
"""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from ticket_triage.routes import router


class HealthResponse(BaseModel):
    """Body of GET /health. ``status`` is ``ok`` when the process can serve traffic."""

    status: Literal["ok"]


app = FastAPI(title="Ticket Triage Service", version="0.1.0")
app.include_router(router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that this process is up. This check does not touch the database."""
    return HealthResponse(status="ok")
