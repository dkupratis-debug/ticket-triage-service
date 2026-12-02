"""HTTP application for the ticket triage service.

Tickets are stored in PostgreSQL and classified by local rules.
Signed-in agents and admins use the ticket routes. Later milestones add the UI.
"""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from ticket_triage.auth import router as auth_router
from ticket_triage.routes import router
from ticket_triage.users import router as users_router


class HealthResponse(BaseModel):
    """Body of GET /health. ``status`` is ``ok`` when the process can serve traffic."""

    status: Literal["ok"]


app = FastAPI(title="Ticket Triage Service", version="0.1.0")
app.include_router(auth_router)
app.include_router(router)
app.include_router(users_router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that this process is up. This check does not touch the database."""
    return HealthResponse(status="ok")
