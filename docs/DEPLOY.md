# Deploy the public demo

This is a $0 demo: the API is a Render free Docker web service, Postgres is Neon free, and the UI is GitHub Pages. Nothing in this file is a secret. Do not commit `SECRET_KEY` or `DATABASE_URL`.

The running demo is the UI at <https://dkupratis-debug.github.io/ticket-triage-service/> and the API at <https://ticket-triage-service-9me2.onrender.com>.

## Where each variable goes

| Variable | Where | Value |
| --- | --- | --- |
| `DATABASE_URL` | Render | The Neon connection string, including `?sslmode=require`. |
| `SECRET_KEY` | Render | A unique string of at least 32 characters. Generate it in the dashboard. It signs JWTs. Do not use a placeholder from this repository. |
| `CORS_ORIGINS` | Render | `https://dkupratis-debug.github.io` |
| `SEED_ON_START` | Render | `true` for this demo. |
| `DEMO_MODE` | Render | `true` for this demo. |
| `TRUST_PROXY` | Render | `true` for this demo. Leave it unset anywhere the process is reached directly. |
| `VITE_API_URL` | GitHub repository variable | `https://ticket-triage-service-9me2.onrender.com` |
| `PORT` | Set by Render | The process reads it. Do not set it yourself. |

`CORS_ORIGINS` is the browser origin only. It has no path and no trailing slash. The Pages site lives at `https://dkupratis-debug.github.io/ticket-triage-service/`, and the origin the browser sends is `https://dkupratis-debug.github.io`. The API rejects `*`.

`VITE_API_URL` is a repository variable, not a secret. The Pages build writes it into the public JavaScript. Set it under Settings → Secrets and variables → Actions → Variables. The workflow `.github/workflows/pages.yml` refuses to publish when the variable is empty. Changing it requires a new Pages build.

## 1. Neon

1. Create a Neon project. The default database name is fine.
2. Copy the connection string Neon shows. It has this shape:

   `postgresql://USER:PASSWORD@HOST/DATABASE?sslmode=require`

3. Keep that string for the Render `DATABASE_URL` field. The API rewrites `postgresql://` to `postgresql+psycopg://` so SQLAlchemy uses the psycopg driver, and it leaves `sslmode=require` in place.

## 2. Render

`render.yaml` is a blueprint with the same variable names and `sync: false` on every one of them, so applying the blueprint does not copy a secret out of git.

1. In Render, create a Blueprint from this repository (or create a Web Service, runtime Docker, Dockerfile at the repository root, free plan).
2. Enter the variables from the table above. `SEED_ON_START` and `DEMO_MODE` accept `true`, `1`, `yes`, or `on`. Any other value, including unset, leaves that switch off.
3. Leave `APP_ENV` unset on Render. `dev` and `test` are the only values that allow a placeholder or short `SECRET_KEY`, and those values are for a laptop and for CI.
4. Render sets `PORT`. The container listens on that port. The health check path is `/health`.
5. On each boot the container runs migrations. When `DEMO_MODE` is on it then deletes every ticket and every user who is not `admin@example.com` or `agent@example.com`, and inserts the five fictional tickets and those two users again. That step is destructive and runs only in demo mode. `SEED_ON_START` still inserts missing rows and does not delete anything. Then Uvicorn starts.
6. `GET /health` returns `{"status":"ok"}`. The public origin is `https://ticket-triage-service-9me2.onrender.com`.

`DEMO_MODE` also refuses `POST /users` and stops accepting new tickets after 200 rows. Login attempts are limited to 10 per minute per client address, in memory, inside the one web process. Expired addresses are dropped from that map. A restart clears the window. `TRUST_PROXY=true` tells the process to read the client from `CF-Connecting-IP`, then the first `X-Forwarded-For` hop. Without that setting the socket peer is used, because those headers can be set by the caller. The free instance sleeps when idle; the first request after sleep can take about a minute.

## 3. GitHub Pages

1. Set the repository variable `VITE_API_URL` to the Render origin.
2. In Settings → Pages → Build and deployment, set Source to GitHub Actions. This repository change does not flip that setting.
3. Push to `main`. `.github/workflows/pages.yml` builds `web/` with Vite `base` `/ticket-triage-service/`, copies `index.html` to `404.html` so a client-side route can load, and publishes the artifact with `actions/deploy-pages`.
4. The site address is `https://dkupratis-debug.github.io/ticket-triage-service/`.

Local `npm run dev`, `npm run build`, and the Compose UI image do not use that base path. Only the Pages build does.

## Demo sign-in

`SEED_ON_START` creates the same two accounts the README documents for local development:

| Email | Password | Role |
| --- | --- | --- |
| `admin@example.com` | `dev-admin-password` | admin |
| `agent@example.com` | `dev-agent-password` | agent |

Those passwords are intentionally public on this demo. They are printed here and in the README so a reviewer can sign in. They are not private credentials, and the demo database should hold only the fictional sample tickets (`@example.com` addresses). Do not put real customer data in it.
