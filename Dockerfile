# syntax=docker/dockerfile:1.7

FROM python:3.11-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src ./src
RUN python -m pip install .

# Scenario fixtures are read-only data the API serves.
COPY data/scenarios ./data/scenarios

# Run as an unprivileged user with a single writable volume for state.
RUN groupadd --gid 10001 recalltrace \
    && useradd --uid 10001 --gid 10001 --no-create-home \
       --shell /usr/sbin/nologin recalltrace \
    && mkdir -p /data \
    && chown recalltrace:recalltrace /data

ENV RECALLTRACE_DATABASE_PATH=/data/recalltrace.db \
    RECALLTRACE_AUDIT_PATH=/data/reliability-audit.jsonl \
    RECALLTRACE_RATE_LIMIT_DB=/data/rate-limit.db \
    RECALLTRACE_SCENARIO_DIRECTORY=/app/data/scenarios \
    RECALLTRACE_LOG_FORMAT=json \
    RECALLTRACE_ENV=production \
    RECALLTRACE_ENABLE_ADMIN_WRITES=false

USER recalltrace

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health/live', timeout=3).status == 200 else 1)"]

# One worker by default. Scale with the compose `deploy.replicas` or a process
# manager; when scaling, keep RECALLTRACE_RATE_LIMIT_BACKEND=sqlite.
#
# --no-proxy-headers is deliberate: RecallTrace enforces X-Forwarded-* trust
# itself via RECALLTRACE_TRUSTED_PROXIES. Letting Uvicorn rewrite the scheme
# first would bypass that check.
CMD ["uvicorn", "recalltrace.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--no-access-log", \
     "--no-proxy-headers"]
