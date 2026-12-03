# ticket-triage-service

[![CI](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/dkupratis-debug/ticket-triage-service)](LICENSE)

A small support desk can record a ticket, see a first guess at its category and priority, and correct that guess. The guess comes from keyword rules in this repository, and each decision includes a sentence that names the rule and the words that matched. Agents and admins sign in with a short-lived JWT. A React app in `web/` is the interface on top of the API.

The Python package and the OpenAPI document still report version `0.1.0`. [CHANGELOG.md](CHANGELOG.md) describes the `1.0.0` release, which is not tagged yet.

## Features

- Create, list, fetch, and update tickets in PostgreSQL. Status is `open`, `in_progress`, `resolved`, or `closed`.
- List filters for status, category, and priority, with `limit` and `offset` paging (default 20, maximum 100).
- On create, local rules set `category`, `priority`, and `triage_reason`. A stated priority is a hint; a content rule can outrank it.
- `POST /tickets/{id}/retriage` runs the rules again from the current title and description.
- `PATCH` can set `priority` or `category`. That manual override stays in place when triage runs again.
- `POST /auth/token` is the OAuth2 password flow and returns a JWT. `GET /auth/me` returns the signed-in user.
- Agents create, list, view, update, and retriage tickets. Admins can also list and create users, and set a ticket to `closed`.
- The browser stores the token in `sessionStorage`, sends it as a bearer token, and returns to the login page on a 401.
- The ticket list pages through the API. The detail page shows the triage reason and offers an override and a retriage button. Agents do not see the user list or the Close ticket button.
- `GET /health` reports that the process is up. It does not touch the database.
- CORS allows only the origins in `CORS_ORIGINS`. The value `*` is rejected.

## Screenshots

These are the Compose UI at <http://localhost:8080>, signed in as the dev agent, with the fictional seed tickets.

![Sign-in page](docs/screenshots/login.png)

![Ticket list with status, category, and priority](docs/screenshots/ticket-list.png)

![Ticket detail, including the triage reason](docs/screenshots/ticket-detail.png)

## Architecture

The browser loads the static React app from the `web` container and sends API calls to the `app` container. Nginx serves the static files. `VITE_API_URL` is baked into the UI image at build time (`http://localhost:8000` in Compose).

```mermaid
flowchart LR
  browser[Browser]
  web["web container<br/>Nginx serves the React app<br/>host port 8080"]
  api["app container<br/>FastAPI and Uvicorn<br/>host port 8000"]
  db[("PostgreSQL 16<br/>host port 5432")]

  browser -->|"HTML, CSS, and JS"| web
  browser -->|"JSON with a bearer token"| api
  api -->|"SQLAlchemy"| db
```

On startup the app container runs `alembic upgrade head`, then Uvicorn. Triage is a pure function in `src/ticket_triage/triage.py`. It does not call another service.

## Tech stack

- Python 3.12, FastAPI, Pydantic, and Uvicorn
- SQLAlchemy 2, Alembic, psycopg, and PostgreSQL 16
- pwdlib with Argon2id for passwords, and PyJWT for tokens
- React 19, TypeScript, Vite, and React Router
- Vitest and Testing Library; ESLint and `tsc`
- pytest, Ruff, and mypy
- Docker Compose, an Nginx image for the UI, and GitHub Actions

## Quick start

Docker Compose is the shortest path. It builds the API and the UI, starts PostgreSQL, and applies migrations.

```bash
docker compose up --build
```

- API: <http://127.0.0.1:8000> (`GET /health` returns `{"status":"ok"}`)
- UI: <http://127.0.0.1:8080>
- PostgreSQL: port 5432, user `ticket`, password `ticket`, database `ticket_triage`

Those database values, and `SECRET_KEY=dev-only-change-me-not-a-real-secret`, come from the placeholders in `.env.example`. Replace `SECRET_KEY` with a long random value before the API is reachable by anyone but you.

Load five fictional tickets and two dev users. A second run leaves existing rows alone. Ticket addresses are `@example.com`.

```bash
docker compose exec app python -m ticket_triage.seed
```

To work on the API without Compose, use Python 3.12, start only the database, and run Uvicorn yourself:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
docker compose up db -d
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
export SECRET_KEY=dev-only-change-me-not-a-real-secret
export ACCESS_TOKEN_EXPIRE_MINUTES=30
export CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
alembic upgrade head
python -m ticket_triage.seed
uvicorn ticket_triage.main:app --reload
```

The UI dev server, pointed at that API:

```bash
cd web
npm install
npm run dev
```

Vite serves <http://localhost:5173>. Restart the API after changing `CORS_ORIGINS`.

## Dev-only users

The seed command creates these accounts for local development. The passwords are placeholders published in this README. They are not production credentials. A public demo that sets `SEED_ON_START=true` uses these same accounts on purpose, so a reviewer can sign in. See [docs/DEPLOY.md](docs/DEPLOY.md).

| Email | Password | Role |
| --- | --- | --- |
| `admin@example.com` | `dev-admin-password` | admin |
| `agent@example.com` | `dev-agent-password` | agent |

```bash
curl -s -X POST http://127.0.0.1:8000/auth/token \
  -d 'username=agent@example.com&password=dev-agent-password'
```

Passwords are hashed with Argon2id. The JWT expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (30 by default). A missing or bad token is 401. A signed-in user with the wrong role is 403.

## Tests

CI has three jobs: Lint and test (Ruff, mypy, pytest), Web (ESLint, `tsc`, Vitest, production build), and Docker image (build the API image and curl `/health`).

Pytest uses the `DATABASE_URL` above. Ticket tests create a separate database named `ticket_triage_test` on that server, migrate it, and clear it between tests. The health test does not use PostgreSQL.

```bash
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
export SECRET_KEY=dev-only-change-me-not-a-real-secret
ruff check .
ruff format --check .
mypy src
pytest
```

From `web/`:

```bash
npm run lint
npm run typecheck
npm test
```

## API

Ticket routes and user routes require a bearer token. `GET /health` does not.

Creating a ticket runs the triage rules. `priority` on that request is the priority the customer stated. The response `category`, `priority`, and `triage_reason` are the rule result. `POST /tickets/{id}/retriage` does not reuse a stated priority. Setting `priority` or `category` with `PATCH` sets `triage_overridden`, and retriage leaves those fields in place.

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| `GET` | `/health` | anyone | Process is up. Does not query the database. |
| `POST` | `/auth/token` | anyone | Form fields `username` (email) and `password`. Returns a JWT. |
| `GET` | `/auth/me` | signed in | The current user. The password is never included. |
| `POST` | `/tickets` | agent or admin | Create and triage a ticket. Status defaults to `open`. Returns 201. |
| `GET` | `/tickets` | agent or admin | Newest first. Query: `status`, `category`, `priority`, `limit` (1–100, default 20), `offset`. |
| `GET` | `/tickets/{id}` | agent or admin | One ticket. Unknown id returns 404. |
| `PATCH` | `/tickets/{id}` | agent or admin | Update any subset of the fields. Omitted fields stay. `status=closed` is admin only. |
| `POST` | `/tickets/{id}/retriage` | agent or admin | Run the rules again. A manual priority or category stays. |
| `GET` | `/users` | admin | List users. |
| `POST` | `/users` | admin | Create a user. A duplicate email returns 409. |

A bad body or query (unknown status, blank title, an email that is not an address, `limit` outside 1–100, a non-integer id) returns 422. A missing ticket returns `{"detail":"Ticket not found"}`.

```bash
curl -s -X POST http://127.0.0.1:8000/tickets \
  -H "Authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' \
  -d '{"title":"Printer jam on floor 3","description":"The shared printer stops halfway through a job.","customer_email":"alex.morgan@example.com"}'
```

## Triage

Priority rules are adapted from [support-qa-toolkit](https://github.com/dkupratis-debug/support-qa-toolkit), an earlier project by this repository's owner. That tool reads a pasted ticket and names the first severity rule that matches, with a one-line rationale. Content outranks the priority written on the ticket. The same patterns and the same order are used here. The levels `critical`, `high`, `medium`, and `low` are stored as `urgent`, `high`, `normal`, and `low`.

Category is a separate first-match keyword check added for this service: billing, then account, then how-to, then bug, otherwise other. `triage_reason` is one sentence for the category and one for the priority, including the rule name and the words that matched.

A stated priority on create is one of `low`, `normal`, `high`, or `urgent`. The rule function also recognizes the toolkit's other labels, such as `critical`, `p0`, and `sev-1`.

To add a rule, edit `src/ticket_triage/triage.py`. Category rules are `_CATEGORY_RULES`: put a more specific pattern earlier in that tuple. Priority checks live in `_priority`, in the order they should win, ahead of the default. Add a row to the table in `tests/test_triage.py` for the new case.

## Project structure

```
src/ticket_triage/
  main.py        FastAPI app, CORS, GET /health
  routes.py      Ticket routes
  auth.py        Login and the current user
  users.py       Admin user routes
  models.py      Ticket and User tables
  schemas.py     Request and response models
  security.py    Password hashing and JWT
  triage.py      Category and priority rules
  db.py          SQLAlchemy session
  config.py      Settings from the environment
  seed.py        Fictional tickets and the two dev users
alembic/         Schema migrations
tests/           pytest
web/             React and TypeScript UI
docker/          API container entrypoint
docker-compose.yml
render.yaml      Render blueprint, with no secret values
docs/DEPLOY.md   Neon, Render, and GitHub Pages steps
.github/workflows/ci.yml
.github/workflows/pages.yml
```

## Live demo

The public URL will go here after the steps in [docs/DEPLOY.md](docs/DEPLOY.md) have been run. This repository is not deployed, and `1.0.0` is not tagged.

## Roadmap

1. Project skeleton, Docker, and CI — done
2. Tickets API and PostgreSQL — done
3. Rule-based auto-triage — done
4. JWT authentication with agent and admin roles — done
5. TypeScript UI — done
6. Portfolio README, diagram, and screenshots — done
7. Public demo on Render, Neon, and GitHub Pages — in progress
