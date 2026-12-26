# ticket-triage-service

[![Walkthrough of the live demo: sign in as the demo agent, view the ticket list, and create a ticket that is auto-triaged with category billing, priority high, and a reason](docs/demo.gif)](https://dkupratis-debug.github.io/ticket-triage-service/)

[![CI](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml/badge.svg)](https://github.com/dkupratis-debug/ticket-triage-service/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/github/license/dkupratis-debug/ticket-triage-service)](LICENSE)

A support desk records a ticket, gets a readable first guess at category and priority from keyword rules, and can correct that guess.

## Try it live

The [no-sign-in walkthrough](https://dkupratis-debug.github.io/ticket-triage-service/?walkthrough=1) uses a fictional missing-invoice ticket. Apply an agent correction and see how the result holds up on a rerun. The example runs entirely in your browser.

[Follow Dave on GitHub](https://github.com/dkupratis-debug) for support tickets you can turn into regression tests.

The UI is <https://dkupratis-debug.github.io/ticket-triage-service/>. API docs are <https://ticket-triage-service-9me2.onrender.com/docs>.

| Email | Password | Role |
| --- | --- | --- |
| `agent@example.com` | `dev-agent-password` | agent |
| `admin@example.com` | `dev-admin-password` | admin |

These passwords are published on purpose so a reviewer can sign in. They are not private credentials.

The API is a Render free web service. The first request after it has been idle can take about a minute while the instance wakes. With `DEMO_MODE` on, a restart restores the five fictional tickets and the two accounts above, and `POST /users` is refused, so the demo cannot create accounts. Ticket create, triage, and override stay available, up to 200 tickets.

A scheduled workflow keeps the demo warm by requesting `GET /health` about every 10 minutes. GitHub pauses scheduled workflows after 60 days without repository activity.

## Ticket list

The list below is the local Compose UI, signed in as the agent, with the fictional seed tickets. The live site shows the same screens.

![Ticket list with status, category, and priority](docs/screenshots/ticket-list.png)

## What it does

An agent opens a ticket and the service answers with a category, a priority, and a sentence that names the rule and the words that matched. The agent can override that decision or run the rules again. An admin can also close a ticket and, outside the public demo, create users.

- Tickets live in PostgreSQL. Status is `open`, `in_progress`, `resolved`, or `closed`.
- The list filters by status, category, and priority, and pages with `limit` and `offset` (default 20, maximum 100).
- On create, local rules set `category`, `priority`, and `triage_reason`. A stated priority is a hint; a content rule can outrank it. The submitted value is stored and returned as `stated_priority`, or null when the request omits it.
- `POST /tickets/{id}/retriage` runs the rules again from the current title and description.
- `PATCH` can set `priority` or `category`. That manual override stays in place when triage runs again.
- `POST /auth/token` is the OAuth2 password flow and returns a short-lived JWT. `GET /auth/me` returns the signed-in user.
- The browser keeps the token in `sessionStorage` when available and otherwise uses memory for the current visit. A 401 signs out only the session that made that request. A failed identity check offers retry before account controls are shown.
- The detail page shows the triage reason. Agents see the ticket screens. The user list and the Close ticket button are for admins.
- `GET /health` reports that the process is up. It does not touch the database.
- CORS allows only the origins in `CORS_ORIGINS`. The value `*` is rejected.
- Titles are at most 200 characters and descriptions at most 5000.

### Triage rules

Priority rules are adapted from [support-qa-toolkit](https://github.com/dkupratis-debug/support-qa-toolkit), an earlier project by this repository's owner. That tool reads a pasted ticket and names the first severity rule that matches, with a one-line rationale. Content outranks the priority written on the ticket. The same patterns and the same order are used here. The levels `critical`, `high`, `medium`, and `low` are stored as `urgent`, `high`, `normal`, and `low`.

Category is a separate first-match keyword check added for this service: billing, then account, then how-to, then bug, otherwise other. `triage_reason` is one sentence for the category and one for the priority, including the rule name and the words that matched.

A stated priority on create is one of `low`, `normal`, `high`, or `urgent`. The rule function also recognizes the toolkit's other labels, such as `critical`, `p0`, and `sev-1`.

## Architecture

On the public demo the browser loads the Pages site and calls the Render API, which uses Neon Postgres. Locally, Compose runs the same three roles: Nginx serves the React app, FastAPI serves JSON, and PostgreSQL stores the rows.

```mermaid
flowchart LR
  browser[Browser]
  web["web<br/>React on Nginx or GitHub Pages"]
  api["API<br/>FastAPI and Uvicorn"]
  db[("PostgreSQL 16+")]

  browser -->|"HTML, CSS, and JS"| web
  browser -->|"JSON with a bearer token"| api
  api -->|"SQLAlchemy"| db
```

Triage is a pure function in `src/ticket_triage/triage.py`. It does not call another service. On startup the API container runs migrations. When `DEMO_MODE` is on it then restores the fictional seed set. `VITE_API_URL` is baked into the UI at build time.

## Tech stack

- Python 3.12, FastAPI, Pydantic, and Uvicorn
- SQLAlchemy 2, Alembic, psycopg, and PostgreSQL 16+
- pwdlib with Argon2id for passwords, and PyJWT for tokens
- React 19, TypeScript, Vite, and React Router
- Vitest and Testing Library; ESLint and `tsc`
- pytest, Ruff, and mypy
- Docker Compose, an Nginx image for the local UI, GitHub Actions, and GitHub Pages

The Python package and the OpenAPI document still report version `0.1.0`. [CHANGELOG.md](CHANGELOG.md) keeps those notes under Unreleased. The `1.0.0` release is not tagged yet.

## Run it locally

Docker Compose is the shortest path. It builds the API and the UI, starts PostgreSQL 16, and applies migrations. `APP_ENV=dev` lets the process use the placeholder signing key from `.env.example`.

```bash
docker compose up --build
```

- API: <http://127.0.0.1:8000> (`GET /health` returns `{"status":"ok"}`)
- UI: <http://127.0.0.1:8080>
- PostgreSQL: port 5432, user `ticket`, password `ticket`, database `ticket_triage`

Those database values, and `SECRET_KEY=dev-only-change-me-not-a-real-secret`, come from the placeholders in `.env.example`. A service that is reachable by anyone but you needs a unique `SECRET_KEY` of at least 32 characters, and `APP_ENV` left unset.

Load five fictional tickets and two dev users. A second run leaves existing rows alone. Ticket addresses are `@example.com`. `DEMO_MODE` is off here, so this command does not delete rows.

```bash
docker compose exec app python -m ticket_triage.seed
```

To work on the API without Compose, use Python 3.12, start only the database, and run Uvicorn yourself:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
docker compose up db -d
export APP_ENV=dev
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

![Sign-in page](docs/screenshots/login.png)

![Ticket detail, including the triage reason](docs/screenshots/ticket-detail.png)

## Dev-only users

The seed command creates the same two accounts shown under Try it live. The passwords are placeholders published in this README.

```bash
curl -s -X POST http://127.0.0.1:8000/auth/token \
  -d 'username=agent@example.com&password=dev-agent-password'
```

Passwords are hashed with Argon2id. The JWT expires after `ACCESS_TOKEN_EXPIRE_MINUTES` (30 by default). A missing or bad token is 401. A signed-in user with the wrong role is 403. Login allows 10 attempts per minute per client address, then 429. That window is stored in the process, and addresses with no attempts left in the window are dropped. `TRUST_PROXY` must be on before `X-Forwarded-For` is used; Compose leaves it off.

Deploy steps, including `DEMO_MODE`, are in [docs/DEPLOY.md](docs/DEPLOY.md). How to report a vulnerability is in [SECURITY.md](SECURITY.md).

## Tests

CI has three jobs: Lint and test (Ruff, mypy, pytest), Web (ESLint, `tsc`, Vitest, production build), and Docker image (build the API image from `requirements.lock` and curl `/health`).

Pytest uses the `DATABASE_URL` above. Ticket tests create a separate database named `ticket_triage_test` on that server, migrate it, and clear it between tests. The health test does not use PostgreSQL. `tests/conftest.py` sets `APP_ENV=test` so the published placeholder key is accepted.

```bash
export APP_ENV=test
export DATABASE_URL=postgresql://ticket:ticket@localhost:5432/ticket_triage
export SECRET_KEY=dev-only-change-me-not-a-real-secret
ruff check .
ruff format --check .
mypy src
pytest
```

From `web/`:

Frontend regressions include delayed filter responses, failed-load recovery, paging while a request is pending, and saves that finish after navigation to another ticket. These tests use controlled HTTP responses; they do not replace the PostgreSQL-backed API tests.

Session tests cover denied browser storage, stale unauthorized responses, and abandoned logins. Logout always clears the current page's session; if the browser refuses storage removal, an older stored token can remain. Logout is not server-side token revocation.

PostgreSQL regressions exercise two independent transactions competing for the final demo ticket slot, release after commit or rollback, and simultaneous attempts to create the same user. The demo cap is serialized until the insert finishes; the database's email uniqueness constraint remains authoritative, with a duplicate reported as HTTP 409.

```bash
npm run lint
npm run typecheck
npm test
```

## API

Ticket routes and user routes require a bearer token. `GET /health` does not.

Creating a ticket runs the triage rules. `priority` on that request is the priority the customer stated. The response `category`, `priority`, and `triage_reason` are the rule result. The response also includes `stated_priority`, that same submitted value, or null when the request omitted it. `POST /tickets/{id}/retriage` does not reuse a stated priority. Setting `priority` or `category` with `PATCH` sets `triage_overridden`, and retriage leaves those fields in place. `stated_priority` stays as it was stored on create.

| Method | Path | Who | What it does |
| --- | --- | --- | --- |
| `GET` | `/health` | anyone | Process is up. Does not query the database. |
| `POST` | `/auth/token` | anyone | Form fields `username` (email) and `password`. Returns a JWT. Ten attempts per minute, then 429. |
| `GET` | `/auth/me` | signed in | The current user. The password is never included. |
| `POST` | `/tickets` | agent or admin | Create and triage a ticket. Status defaults to `open`. Returns 201, including `stated_priority`. Demo mode stops at 200 tickets. |
| `GET` | `/tickets` | agent or admin | Newest first. Query: `status`, `category`, `priority`, `limit` (1–100, default 20), `offset`. |
| `GET` | `/tickets/{id}` | agent or admin | One ticket. Unknown id returns 404. |
| `PATCH` | `/tickets/{id}` | agent or admin | Update any subset of the fields. Omitted fields stay. `status=closed` is admin only. |
| `POST` | `/tickets/{id}/retriage` | agent or admin | Run the rules again. A manual priority or category stays. |
| `GET` | `/users` | admin | List users. |
| `POST` | `/users` | admin | Create a user. A duplicate email returns 409. Demo mode returns 403. |

A bad body or query (unknown status, blank title, an email that is not an address, `limit` outside 1–100, a non-integer id) returns 422. A missing ticket returns `{"detail":"Ticket not found"}`.

```bash
curl -s -X POST http://127.0.0.1:8000/tickets \
  -H "Authorization: Bearer $TOKEN" \
  -H 'content-type: application/json' \
  -d '{"title":"Printer jam on floor 3","description":"The shared printer stops halfway through a job.","customer_email":"alex.morgan@example.com"}'
```

## Adding a triage rule

Edit `src/ticket_triage/triage.py`. Category rules are `_CATEGORY_RULES`: put a more specific pattern earlier in that tuple. Priority checks live in `_priority`, in the order they should win, ahead of the default. Add a row to the table in `tests/test_triage.py` for the new case.

## Project structure

```
src/ticket_triage/
  main.py        FastAPI app, CORS, security headers, GET /health
  routes.py      Ticket routes
  auth.py        Login and the current user
  users.py       Admin user routes
  models.py      Ticket and User tables
  schemas.py     Request and response models
  security.py    Password hashing and JWT
  triage.py      Category and priority rules
  rate_limit.py  In-memory login limit
  demo.py        Demo reset, used only when DEMO_MODE is on
  db.py          SQLAlchemy session
  config.py      Settings from the environment
  seed.py        Fictional tickets and the two dev users
alembic/         Schema migrations
tests/           pytest
web/             React and TypeScript UI
docker/          API container entrypoint
docker-compose.yml
render.yaml      Render blueprint, with no secret values
requirements.lock
docs/DEPLOY.md   Neon, Render, and GitHub Pages steps
SECURITY.md
.github/workflows/ci.yml
.github/workflows/pages.yml
```

## Roadmap

1. Project skeleton, Docker, and CI — done
2. Tickets API and PostgreSQL — done
3. Rule-based auto-triage — done
4. JWT authentication with agent and admin roles — done
5. TypeScript UI — done
6. Portfolio README, diagram, and screenshots — done
7. Public demo on Render, Neon, and GitHub Pages — done
