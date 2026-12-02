FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml README.md alembic.ini ./
COPY src ./src
COPY alembic ./alembic
COPY docker/entrypoint.sh /app/docker-entrypoint.sh

RUN pip install --no-cache-dir --disable-pip-version-check --root-user-action=ignore . \
    && chmod +x /app/docker-entrypoint.sh

# The server does not need root. Bind to 8000, which is unprivileged.
RUN useradd --create-home --system --user-group app
USER app

EXPOSE 8000

CMD ["uvicorn", "ticket_triage.main:app", "--host", "0.0.0.0", "--port", "8000"]
