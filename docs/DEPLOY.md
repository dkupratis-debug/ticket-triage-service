# Deploy the public demo

This is a $0 demo: the API is a Render free Docker web service, Postgres is Neon free, and the UI is GitHub Pages. Nothing in this file is a secret. Do not commit `SECRET_KEY` or `DATABASE_URL`.

The live-demo section of the README stays empty until these steps have been done and the URLs exist.

## Where each variable goes

| Variable | Where | Value |
| --- | --- | --- |
| `DATABASE_URL` | Render | The Neon connection string, including `?sslmode=require`. |
| `SECRET_KEY` | Render | A long random string. Generate it in the dashboard. It signs JWTs. |
| `CORS_ORIGINS` | Render | `https://dkupratis-debug.github.io` |
| `SEED_ON_START` | Render | `true` for this demo. |
| `VITE_API_URL` | GitHub repository variable | The public Render origin, such as `https://ticket-triage-api.onrender.com`. |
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
2. Enter the four variables from the table above. `SEED_ON_START` must be the string `true` (also accepted: `1`, `yes`, `on`). Any other value, including unset, skips seeding.
3. Render sets `PORT`. The container listens on that port. The health check path is `/health`.
4. On each boot the container runs migrations, then seeds only when `SEED_ON_START` is on, then starts Uvicorn.
5. When the service is up, open `https://<your-service>.onrender.com/health`. The body is `{"status":"ok"}`. Copy the origin, with no path, for `VITE_API_URL`.

Seeding inserts the five fictional tickets only when the tickets table is empty, and inserts each demo user only when that email is missing. Leaving `SEED_ON_START=true` on later boots does not duplicate those rows, and it does not insert anything else.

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
