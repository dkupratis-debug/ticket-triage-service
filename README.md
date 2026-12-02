# ticket-triage-service

[![CI](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml)

A support-ticket triage web service. It will accept tickets, store them in PostgreSQL, and assign a priority and queue with rules an on-call engineer can read. Agents and admins will sign in with JWT, and a small TypeScript UI will sit on the API. Docker and CI are in place first so every later milestone is checked the same way.

## Roadmap

1. Project skeleton, Docker, and CI — done
2. Tickets API and PostgreSQL — done
3. Rule-based auto-triage engine — done
4. JWT authentication with agent and admin roles — done
5. **TypeScript UI** — in progress
6. Deploy and v1.0.0

## Tech stack

- Python 3.12, FastAPI, and Uvicorn
- SQLAlchemy 2 and Alembic
- PostgreSQL 16
- PyJWT and pwdlib (Argon2id) for login
- pytest, Ruff, and mypy
- Docker and GitHub Actions

Milestone 6 deploys the service.

## Run locally

Requires Python 3.12 and PostgreSQL. The commands below use the placeholder credentials in `.env.example`.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
docker compose up db -d
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
export SECRET_KEY=dev-only-change-me-not-a-real-secret
export ACCESS_TOKEN_EXPIRE_MINUTES=30
alembic upgrade head
uvicorn ticket_triage.main:app --reload
```

Open <http://127.0.0.1:8000/health>. The response is `{"status":"ok"}`. That check does not touch the database.

Load five fictional tickets (example.com addresses only), one for each category, plus two dev-only users. A second run leaves existing rows alone:

```bash
python -m ticket_triage.seed
```

## Run with Docker

```bash
docker compose up --build
```

The app container runs `alembic upgrade head` and then Uvicorn. The API listens on <http://127.0.0.1:8000>. PostgreSQL listens on port 5432. The database user, password, and database name are the placeholders in `.env.example` (`ticket` / `ticket` / `ticket_triage`).

Seed the same fictional tickets and dev users from inside the app container:

```bash
docker compose exec app python -m ticket_triage.seed
```

## Auth

Ticket routes and user routes require a bearer token. `GET /health` does not. `POST /auth/token` is the OAuth2 password flow: send form fields `username` (the email) and `password`. The response is a JWT that expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (30 by default). `GET /auth/me` returns the signed-in user and never returns a password.

Agents can create, list, view, update, and retriage tickets. Only an admin can `POST /users`, `GET /users`, or set a ticket's status to `closed`. A missing or bad token is 401. A signed-in user with the wrong role is 403.

Passwords are hashed with Argon2id. `SECRET_KEY` signs the tokens. The value in `.env.example` and Compose is a local placeholder, not a secret to reuse anywhere else. Set a long random value before the API is reachable by anyone but you.

The seed command creates two fictional users for local development only:

| Email | Password | Role |
| --- | --- | --- |
| `admin@example.com` | `dev-admin-password` | admin |
| `agent@example.com` | `dev-agent-password` | agent |

```bash
curl -s -X POST http://127.0.0.1:8000/auth/token \
  -d 'username=agent@example.com&password=dev-agent-password'
```

## API

Creating a ticket runs the triage rules. `priority` on that request is the priority the customer stated; a content rule can outrank it. The response `category`, `priority`, and `triage_reason` are the rule result. `POST /tickets/{id}/retriage` runs the rules again from the current title and description, and does not reuse a stated priority. `PATCH` can set `priority` or `category`; that is a manual override, and retriage leaves it in place.

| Method | Path | What it does |
| --- | --- | --- |
| `POST` | `/tickets` | Create a ticket and triage it. Status defaults to `open`. Returns 201. |
| `GET` | `/tickets` | List tickets, newest first. Query: `status`, `category`, `priority`, `limit` (1–100, default 20), `offset` (default 0). |
| `GET` | `/tickets/{id}` | Fetch one ticket. Unknown id returns 404. |
| `PATCH` | `/tickets/{id}` | Change any subset of the fields. Omitted fields stay. Setting `priority` or `category` locks them. |
| `POST` | `/tickets/{id}/retriage` | Run the rules again. A manual priority or category stays as it was. |

Statuses are `open`, `in_progress`, `resolved`, and `closed`. A bad body or query (unknown status, blank title, email that is not an address, `limit` outside 1–100) returns 422. An id that is not an integer returns 422. A missing ticket returns `{"detail":"Ticket not found"}`.

```bash
curl -s -X POST http://127.0.0.1:8000/tickets \
  -H 'content-type: application/json' \
  -d '{"title":"Printer jam on floor 3","description":"The shared printer stops halfway through a job.","customer_email":"alex.morgan@example.com"}'

curl -s 'http://127.0.0.1:8000/tickets?status=open&limit=20&offset=0'
```

## Triage

The priority rules are adapted from [support-qa-toolkit](https://github.com/dkupratis-debug/support-qa-toolkit), an earlier project by this repository's owner. That tool reads a pasted ticket and names the first severity rule that matches, with a one-line rationale. Content outranks the priority written on the ticket. The same patterns and the same order are used here. The levels `critical`, `high`, `medium`, and `low` are stored as `urgent`, `high`, `normal`, and `low`.

Category is a separate first-match keyword check, added for this service: billing, then account, then how-to, then bug, otherwise other. `triage_reason` is one sentence for the category and one for the priority, including the rule name and the words that matched.

A stated priority on create is one of `low`, `normal`, `high`, or `urgent`. The rule function also recognizes the toolkit's other labels, such as `critical`, `p0`, and `sev-1`. `POST /tickets/{id}/retriage` looks only at the title and description. If `PATCH` set `priority` or `category`, `triage_overridden` is true and retriage does not replace them.

To add a rule, edit `src/ticket_triage/triage.py`. Category rules are `_CATEGORY_RULES`: put a more specific pattern earlier in that tuple. Priority checks live in `_priority`, in the order they should win, ahead of the default. Add a row to the table in `tests/test_triage.py` for the new case.

## Web UI

The browser app lives in `web/`. It signs in through `POST /auth/token`, keeps the token in `sessionStorage`, and returns to the login page when the API responds 401. Agents see tickets. Admins also see the user list and a Close ticket button.

Run it against an API on port 8000:

```bash
cd web
npm install
npm run dev
```

The list loads 20 tickets at a time and sends the status, category, and priority filters to the API, so older tickets stay reachable with Next.

Vite serves <http://localhost:5173>. The API must allow that origin. `CORS_ORIGINS` in `.env.example` lists the local UI origins. The API rejects `*` so a production config cannot silently allow every site. Restart the API after changing the variable.

`docker compose up --build` also builds the UI and serves it at <http://localhost:8080>. The page calls the API at <http://localhost:8000>. Sign in with the dev users above (`agent@example.com` / `dev-agent-password`, or the admin account).

From `web/`, `npm run lint` runs ESLint, `npm run typecheck` runs `tsc`, and `npm test` runs Vitest.

## Tests

CI runs Ruff, mypy, and pytest. The pytest job starts PostgreSQL 16. Ticket tests create a separate database named `ticket_triage_test` on that server, migrate it, and clear it between tests. They leave the application database alone. The health test does not use PostgreSQL.

```bash
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
ruff check .
ruff format --check .
mypy src
pytest
```
