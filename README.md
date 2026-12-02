# ticket-triage-service

[![CI](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml)

A support-ticket triage web service. It will accept tickets, store them in PostgreSQL, and assign a priority and queue with rules an on-call engineer can read. Agents and admins will sign in with JWT, and a small TypeScript UI will sit on the API. Docker and CI are in place first so every later milestone is checked the same way.

## Roadmap

1. **Project skeleton, Docker, and CI** — in progress
2. Tickets CRUD and PostgreSQL
3. Rule-based auto-triage engine
4. JWT authentication with agent and admin roles
5. TypeScript UI
6. Deploy and v1.0.0

## Tech stack

- Python 3.12, FastAPI, and Uvicorn
- PostgreSQL 16 (started by Docker Compose; the app does not query it yet)
- pytest, Ruff, and mypy
- Docker and GitHub Actions

Later milestones add JWT auth, the triage rules, and the TypeScript UI.

## Run locally

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
uvicorn ticket_triage.main:app --reload
```

Open <http://127.0.0.1:8000/health>. The response is `{"status":"ok"}`.

Copy `.env.example` to `.env` when you want the `DATABASE_URL` placeholder available. Nothing in this milestone reads it.

## Run with Docker

```bash
docker compose up --build
```

The API listens on <http://127.0.0.1:8000>. PostgreSQL listens on port 5432. The database user, password, and database name are the placeholders in `.env.example` (`ticket` / `ticket` / `ticket_triage`).

## Tests

CI runs these four commands:

```bash
ruff check .
ruff format --check .
mypy src
pytest
```
