"""HTTP application for the ticket triage service.

Tickets are stored in PostgreSQL and classified by local rules.
Signed-in agents and admins use the ticket routes. The browser UI
in ``web/`` calls this API.
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from ticket_triage.auth import router as auth_router
from ticket_triage.config import get_cors_origins, validate_secret_key
from ticket_triage.headers import SecurityHeadersMiddleware
from ticket_triage.routes import router
from ticket_triage.users import router as users_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Reject a weak signing key before the process serves traffic."""
    validate_secret_key()
    yield


class HealthResponse(BaseModel):
    """Body of GET /health. ``status`` is ``ok`` when the process can serve traffic."""

    status: Literal["ok"]


app = FastAPI(title="Ticket Triage Service", version="0.1.0", lifespan=lifespan)

_cors_origins = get_cors_origins()
if _cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_cors_origins,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )

app.add_middleware(SecurityHeadersMiddleware)

app.include_router(auth_router)
app.include_router(router)
app.include_router(users_router)


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that this process is up. This check does not touch the database."""
    return HealthResponse(status="ok")
