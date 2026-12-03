#!/bin/sh
set -eu
alembic upgrade head
python -m ticket_triage.demo_reset
if python -c 'from ticket_triage.config import seed_on_start; raise SystemExit(0 if seed_on_start() else 1)'
then
  python -m ticket_triage.seed
fi
port=$(python -c 'from ticket_triage.config import get_port; print(get_port())')
exec uvicorn ticket_triage.main:app --host 0.0.0.0 --port "$port"
