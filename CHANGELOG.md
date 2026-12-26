# Changelog

This file follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

The public demo is live. The `1.0.0` release is pending, and the Python package and OpenAPI metadata currently report `0.1.0`.

### Fixed

- Concurrent demo ticket creates share a PostgreSQL transaction lock so they cannot both claim the last slot. Simultaneous user creation with the same email returns the existing HTTP 409 conflict response; unrelated integrity errors remain errors.
- Browser storage failures no longer prevent sign-in, initial rendering or in-memory logout. Late responses and abandoned logins cannot clear or overwrite a later session. An unavailable identity check offers retry before account controls are shown.
- Changing a ticket filter or page hides the previous response until the new request succeeds. Failed loads show a retry action without stale rows or a continuing loading message.
- Navigating between ticket detail URLs resets the displayed ticket and pending edits. A late save for an earlier ticket cannot replace the current display. Invalid numeric IDs are rejected before an API request.

### Added

- `POST /tickets` stores the priority a customer submits and returns it as `stated_priority`. The triaged `priority` is unchanged. A request that omits priority stores null. `PATCH` and retriage leave `stated_priority` in place.
- FastAPI service with `GET /health`, which does not query the database.
- Ticket storage in PostgreSQL through SQLAlchemy 2 and Alembic: create, fetch, update, and a newest-first list with status, category, and priority filters plus `limit` and `offset`.
- Rule-based triage on create. The stored result is a category, a priority, and a `triage_reason` that names the matching rule. `POST /tickets/{id}/retriage` runs the rules again. A manual `PATCH` of priority or category is kept.
- Priority patterns adapted from [support-qa-toolkit](https://github.com/dkupratis-debug/support-qa-toolkit). Category rules (billing, account, how-to, bug, other) are specific to this service.
- Login with the OAuth2 password flow and a short-lived JWT signed by `SECRET_KEY`. Passwords are hashed with Argon2id. Agents handle tickets. Admins can also manage users and close a ticket.
- React and TypeScript UI: sign in, ticket list, ticket detail with the triage reason, create, override, and retriage. The token lives in `sessionStorage`. A 401 returns to the login page. Admin-only controls stay hidden from agents.
- CORS limited to the origins in `CORS_ORIGINS`. A wildcard origin is rejected.
- Docker Compose for PostgreSQL, the API, and the UI. The API container applies migrations before it serves traffic.
- GitHub Actions jobs for the Python checks, the web checks, and an API image smoke test against `/health`.
- A seed command with five fictional tickets and two dev-only users (`admin@example.com` and `agent@example.com`).
- Deploy configuration for a public demo: the API listens on `PORT`, accepts a Neon `postgresql://...?sslmode=require` URL, and seeds the fictional demo data only when `SEED_ON_START` is on. `docs/DEPLOY.md` and `render.yaml` name the Render, Neon, and GitHub Pages settings.

### Security

- `DEMO_MODE` (off unless set) refuses `POST /users`, caps the demo at 200 tickets, and on startup deletes tickets and extra users before restoring the five fictional tickets and the two documented demo accounts. That reset does not run when demo mode is off, and there is no HTTP route for it.
- `POST /auth/token` allows 10 attempts per minute per client address in one process, then returns 429 with `Retry-After`. Expired attempts are not counted, and an address with none left is removed. `X-Forwarded-For` and `CF-Connecting-IP` are used only when `TRUST_PROXY` is on.
- The process refuses a documented placeholder `SECRET_KEY`, or one shorter than 32 characters, unless `APP_ENV` is `dev` or `test`.
- Runtime Python dependencies are locked in `requirements.lock`. Dependabot watches pip, npm, and GitHub Actions. Actions are pinned to commit SHAs.
- Responses send HSTS, `nosniff`, `DENY` framing, `no-referrer`, a minimal Permissions-Policy, and a Content-Security-Policy. `/docs` and `/redoc` allow the Swagger CDN.
- `SECURITY.md` describes how to report a vulnerability and that the demo accounts are public.
