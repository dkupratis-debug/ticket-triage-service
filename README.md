# ticket-triage-service

[![CI](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml)

A support-ticket triage web service. It will accept tickets, store them in PostgreSQL, and assign a priority and queue with rules an on-call engineer can read. Agents and admins will sign in with JWT, and a small TypeScript UI will sit on the API. Docker and CI are in place first so every later milestone is checked the same way.

## Roadmap

1. Project skeleton, Docker, and CI — done
2. **Tickets API and PostgreSQL** — in progress
3. Rule-based auto-triage engine
4. JWT authentication with agent and admin roles
5. TypeScript UI
6. Deploy and v1.0.0

## Tech stack

- Python 3.12, FastAPI, and Uvicorn
- SQLAlchemy 2 and Alembic
- PostgreSQL 16
- pytest, Ruff, and mypy
- Docker and GitHub Actions

Later milestones add the triage rules, JWT auth, and the TypeScript UI.

## Run locally

Requires Python 3.12 and PostgreSQL. The commands below use the placeholder credentials in `.env.example`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
docker compose up db -d
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
alembic upgrade head
uvicorn ticket_triage.main:app --reload
```

Open <http://127.0.0.1:8000/health>. The response is `{"status":"ok"}`. That check does not touch the database.

Load four fictional tickets (example.com addresses only). A second run leaves the table alone:

```bash
python -m ticket_triage.seed
```

## Run with Docker

```bash
docker compose up --build
```

The app container runs `alembic upgrade head` and then Uvicorn. The API listens on <http://127.0.0.1:8000>. PostgreSQL listens on port 5432. The database user, password, and database name are the placeholders in `.env.example` (`ticket` / `ticket` / `ticket_triage`).

Seed the same fictional tickets from inside the app container:

```bash
docker compose exec app python -m ticket_triage.seed
```

## API

`priority` and `category` are optional. Milestone 3's triage rules will fill them; until then they stay null unless a client sends them.

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/tickets` | Create a ticket. Status defaults to `open`. Returns 201. |
| `GET` | `/tickets` | List tickets, newest first. Query: `status`, `limit` (1–100, default 20), `offset` (default 0). |
| `GET` | `/tickets/{id}` | Fetch one ticket. Unknown id returns 404. |
| `PATCH` | `/tickets/{id}` | Change any subset of the fields. Omitted fields stay. `null` clears `priority` or `category` only. |

Statuses are `open`, `in_progress`, `resolved`, and `closed`. A bad body or query (unknown status, blank title, email that is not an address, `limit` outside 1–100) returns 422. An id that is not an integer returns 422. A missing ticket returns `{"detail":"Ticket not found"}`.

```bash
curl -s -X POST http://127.0.0.1:8000/tickets \
  -H 'content-type: application/json' \
  -d '{"title":"Printer jam on floor 3","description":"The shared printer stops halfway through a job.","customer_email":"alex.morgan@example.com"}'

curl -s 'http://127.0.0.1:8000/tickets?status=open&limit=20&offset=0'
```

## Tests

CI runs Ruff, mypy, and pytest. The pytest job starts PostgreSQL 16. Ticket tests create a separate database named `ticket_triage_test` on that server, migrate it, and clear it between tests. They leave the application database alone. The health test does not use PostgreSQL.

```bash
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
ruff check .
ruff format --check .
mypy src
pytest
```
