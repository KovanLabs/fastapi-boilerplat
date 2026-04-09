# Enterprise FastAPI Boilerplate

Configuration-first FastAPI boilerplate for enterprise APIs with multi-database support and pluggable authentication.

## Features

- FastAPI + Pydantic v2
- SQLAlchemy ORM with dedicated engines
  - PostgreSQL async engine
  - MySQL async engine
  - Oracle dedicated engine
- MongoDB async client (Motor)
- Redis-backed caching + rate limiting middleware (in-memory fallback)
- Alembic migrations for relational schema evolution
- OpenTelemetry instrumentation (FastAPI, SQLAlchemy, Mongo) with Datadog OTLP support
- Auth mode switching by configuration
  - `custom_jwt`
  - `api_key`
  - `entra`
- Tag-based health checks for each dependency
- Kubernetes-ready probes (`/livez`, `/readyz`)
- CI workflow with lint, compile, and smoke tests

## Documentation Map

- Configuration reference: [docs/configuration.md](docs/configuration.md)
- Runbook and operations: [docs/operations.md](docs/operations.md)
- EKS manifests: [deploy/k8s/README.md](deploy/k8s/README.md)

## Project Structure

```text
app/
  api/
    deps.py
    v1/
      router.py
      routes/
        auth.py
        users.py
        items.py
        health.py
  core/
    auth_provider.py
    config.py
    logging.py
    redis.py
    security.py
    telemetry.py
  db/
    base.py
    session.py
    seed.py
    models/
      user.py
      item.py
  middleware/
    cache.py
    rate_limit.py
    request_context.py
  schemas/
  services/
  main.py
alembic/
docker-compose.yml
.github/workflows/ci.yml
tests/
scripts/
```

## Quick Start (Local)

```bash
pip install -e .[dev]
cp .env.example .env
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Open API docs:

- http://localhost:8000/docs

## One-Command Infra + API

```bash
docker compose up -d --build
```

This starts PostgreSQL, MySQL, Oracle Free, MongoDB, Redis, and the API. It also includes optional telemetry containers.

## EKS (Kubernetes) Quick Start

Starter manifests live under `deploy/k8s/`.

- Configure your Docker image in `deploy/k8s/deployment.yaml`
- Configure secrets (DB DSN, JWT secret, bucket) in `deploy/k8s/secret.yaml`
- Apply manifests:

```bash
kubectl apply -f deploy/k8s/
```

Run migrations (one-off Job):

```bash
kubectl apply -f deploy/k8s/job-migrate.yaml
```

## Endpoints

- **Root**: `GET /`
- **Kubernetes probes**:
  - `GET /livez` (liveness, no dependency checks)
  - `GET /readyz` (readiness, fast)
- **Health** (deep dependency checks):
  - `GET /api/v1/health`
  - `GET /api/v1/health/postgres`
  - `GET /api/v1/health/mysql`
  - `GET /api/v1/health/oracle`
  - `GET /api/v1/health/mongodb`
  - `GET /api/v1/health/redis`

## Auth Modes

Set `AUTH_PROVIDER` in `.env`:

- `custom_jwt`
  - enables `/api/v1/auth/register` and `/api/v1/auth/login`
- `api_key`
  - requires `STATIC_API_KEY_HEADER` + `STATIC_API_KEY_VALUE`
- `entra`
  - requires Entra issuer/audience/JWKS-related settings

Inspect active mode:

```bash
curl -s http://localhost:8000/api/v1/auth/provider
```

## Dummy Seed User

- Email: `admin@example.com`
- Password: `Admin@12345`

## Configuration (Environment Variables)

All behavior is driven via environment variables (see `.env.example`). In production on EKS you should use ConfigMaps/Secrets (or External Secrets + IRSA).

### App

- **`APP_ENV`**: `development|production` (string)
- **`APP_PORT`**: listen port (int)
- **`DEBUG`**: enables debug mode (bool)

### Logging

- **`LOG_LEVEL`**: `DEBUG|INFO|WARNING|ERROR`
- **`LOG_JSON`**: `true|false`

Logs automatically include:
- `request_id` (per request)
- `trace_id` / `span_id` (when OTel spans are active)

### Databases

- **`POSTGRES_DSN`**: `postgresql+asyncpg://...`
- **`MYSQL_DSN`**: `mysql+aiomysql://...`
- **`ORACLE_DSN`**: `oracle+oracledb://...`
- **`MONGODB_DSN`**, **`MONGODB_DB_NAME`**

### Startup safety

Use these to control schema/seed behavior (recommended `false` on EKS):

- **`SKIP_STARTUP_DB`**: skip startup DB work entirely
- **`CREATE_DB_SCHEMA_ON_STARTUP`**: if `true`, runs `Base.metadata.create_all` for Postgres
- **`SEED_DUMMY_DATA_ON_STARTUP`**: if `true`, inserts the dummy seed user

Recommended for EKS:
- `CREATE_DB_SCHEMA_ON_STARTUP=false`
- `SEED_DUMMY_DATA_ON_STARTUP=false`
- run migrations as a Job (`deploy/k8s/job-migrate.yaml`)

### OpenTelemetry + Datadog APM (OTLP)

- **`OTEL_ENABLED`**: enables spans and trace/log correlation (bool)
- **`OTEL_SERVICE_NAME`**: service name
- **`OTEL_EXPORTER_OTLP_ENDPOINT`**: base endpoint, app sends to `${OTEL_EXPORTER_OTLP_ENDPOINT}/v1/traces`

Local dev (Datadog Agent OTLP receiver on same machine):
- `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318`

EKS:
- use Datadog Agent DaemonSet and set endpoint to the node IP (`deploy/k8s/configmap.yaml` does this via `DD_AGENT_HOST`)

### SQL query timing logs (per query)

- **`SQL_QUERY_LOGGING_ENABLED`**: `true|false`
- **`SQL_QUERY_LOGGING_LEVEL`**: `INFO|DEBUG|...`

When enabled, each SQL execution logs `db.query` with `elapsed_ms` and the (truncated) statement.

### Cache + Rate limiting

- **Redis**
  - `REDIS_ENABLED=true|false`
  - `REDIS_URL=redis://...`
- **Response caching**
  - `CACHE_ENABLED=true|false`
  - `CACHE_DEFAULT_TTL_SECONDS`
  - `CACHE_MAX_BODY_BYTES`
  - `CACHE_INCLUDE_PATHS`
  - `CACHE_EXCLUDE_PATHS`
- **Rate limiting**
  - `RATE_LIMIT_ENABLED=true|false`
  - `RATE_LIMIT_REQUESTS`
  - `RATE_LIMIT_WINDOW_SECONDS`
  - `RATE_LIMIT_EXEMPT_PATHS` (includes `/livez,/readyz` in code defaults)

### Parquet disk cache (PyArrow)

- **`PARQUET_CACHE_ENABLED`**
- **`PARQUET_CACHE_DIR`**
- **`PARQUET_CACHE_TTL_SECONDS`**

Notes:
- On EKS, local disk is ephemeral. Use this only as best-effort per-pod cache unless you mount PVC/EFS.

### S3 service (boto3)

Service lives at `app/services/s3_service.py` and exposes:
- `upload_object(key, data, content_type=None)`
- `get_object(key)`
- `delete_object(key)`

Configuration:
- **`S3_ENABLED`**
- **`S3_REGION_NAME`**
- **`S3_ENDPOINT_URL`** (optional; useful for MinIO/localstack)
- **`S3_BUCKET_NAME`**
- **`S3_ACCESS_KEY_ID`**, **`S3_SECRET_ACCESS_KEY`** (optional)

On EKS, prefer **IRSA**:
- leave `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` empty
- annotate the ServiceAccount with an IAM role (`deploy/k8s/serviceaccount.yaml`)

## Health Checks (deep dependency checks)

- `GET /api/v1/health`
- `GET /api/v1/health/postgres`
- `GET /api/v1/health/mysql`
- `GET /api/v1/health/oracle`
- `GET /api/v1/health/mongodb`
- `GET /api/v1/health/redis`

## Test and CI

Run locally:

```bash
bash scripts/lint.sh
bash scripts/test.sh
```

GitHub Actions CI:

- Ruff check
- Python compile check
- pytest smoke suite
