## EKS deployment (starter manifests)

These manifests are a baseline for running this FastAPI service on EKS.

### Key behaviors

- **Migrations** run as a one-off Kubernetes Job (`job-migrate.yaml`).
- App pods do **not** auto-create DB schema in production (`CREATE_DB_SCHEMA_ON_STARTUP=false`).
- `/livez` and `/readyz` are available for Kubernetes probes.
- OpenTelemetry traces are exported to the Datadog Agent via OTLP/HTTP.
- S3 access is intended to use **IRSA** (no static keys in env).

### Apply

1. Build/push your Docker image and set it in `deployment.yaml`.
2. Set `POSTGRES_DSN` (or your DB DSN) in `secret.yaml`.
3. Apply:

```bash
kubectl apply -f deploy/k8s/
```

