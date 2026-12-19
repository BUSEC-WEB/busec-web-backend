# DEVELOPMENT IMAGE FOR THE API (NOT FOR PRODUCTION); see "Run everything in Docker" in README.md.
FROM python:3.12-slim

ARG UID=1000
ARG GID=1000

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    POETRY_NO_INTERACTION=1 \
    POETRY_REQUESTS_TIMEOUT=120 \
    POETRY_INSTALLER_MAX_WORKERS=2 \
    VIRTUAL_ENV=/opt/venv \
    PATH="/opt/venv/bin:/opt/poetry/bin:$PATH"

# socat forwards the container's localhost ports to the database and MinIO containers,
# so the same .env works in and out of Docker. Saves a lot of onboarding friction. make runs the Makefile commands.
RUN apt-get update \
    && apt-get install -y --no-install-recommends socat make \
    && rm -rf /var/lib/apt/lists/*

# Run as an ordinary user, so files the container writes into the mounted folder (on Linux and WSL2) aren't owned by root. Matching the default first-user UID on Linux/WSL2 prevents permission errors when the container generates files (like migrations or logs) in mounted volumes.
RUN groupadd --gid $GID app \
    && useradd --uid $UID --gid $GID --create-home app

# Decoupled /opt/venv and /opt/poetry, placing virtual environment outside /app prevents bind-mounts (-v .:/app) from overwriting or hiding installed dependencies while isolating Poetry prevents dependency conflicts.
RUN python -m venv /opt/poetry \
    && /opt/poetry/bin/pip install --no-cache-dir "poetry==2.4.1" \
    && python -m venv /opt/venv \
    && chown -R app:app /opt/venv

WORKDIR /app
COPY --chown=app:app pyproject.toml poetry.lock ./
RUN poetry install --no-root --no-cache

COPY --chown=app:app . .

USER app

EXPOSE 8000
