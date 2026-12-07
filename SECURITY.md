# Security

## Reporting a vulnerability

Use GitHub private vulnerability reporting for this repository: Security → Report a vulnerability. If that form is unavailable, open a GitHub issue and leave out exploit steps, payloads, and anything that would let someone else repeat the problem.

## Public demo

The hosted demo publishes two accounts on purpose:

| Email | Password | Role |
| --- | --- | --- |
| `admin@example.com` | `dev-admin-password` | admin |
| `agent@example.com` | `dev-agent-password` | agent |

Those passwords are documentation, not private credentials. With `DEMO_MODE=true`, a process start deletes every ticket and every user who is not one of those two accounts, then restores the five fictional tickets. The demo refuses `POST /users`. Do not put real customer data in the demo database.

`SECRET_KEY` for the hosted API is set in the Render dashboard and is not in this repository. The values in `.env.example` and in CI are placeholders. The process rejects a placeholder or a key shorter than 32 characters unless `APP_ENV` is `dev` or `test`.

## Database diagnostics

The database engine omits bound parameter values from SQLAlchemy logs and statement error formatting.
