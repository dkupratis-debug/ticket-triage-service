"""HTTP application for the ticket triage service.

Later milestones add tickets, the database, triage rules, and authentication
on this same app. This milestone only serves a liveness check.
"""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Body of GET /health. `status` is `ok` when the process can serve traffic."""

    status: Literal["ok"]


app = FastAPI(title="Ticket Triage Service", version="0.1.0")


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that this process is up."""
    return HealthResponse(status="ok")
