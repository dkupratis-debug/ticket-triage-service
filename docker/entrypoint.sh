#!/bin/sh
set -eu
alembic upgrade head
exec uvicorn ticket_triage.main:app --host 0.0.0.0 --port 8000
