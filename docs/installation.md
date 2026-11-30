# Installation and Operations

## Local Docker Compose

### Prerequisites

- Docker Engine 24 or newer
- Docker Compose v2
- 4 CPU cores and 8 GiB RAM available to Docker
- Backend and frontend `Dockerfile` files whose resulting processes bind to `0.0.0.0:8000` and `0.0.0.0:3000`
- Provider credentials required by the backend

### Configure

```sh
cp .env.example .env
```

Replace the database, bootstrap, MinIO, and JWT signing secrets, then choose a public URL. `DATABASE_URL` must use the Compose hostname `postgres`, not `localhost`, the `postgresql+asyncpg` driver, and a password matching `POSTGRES_PASSWORD`. The default deterministic model needs no hosted API credential; set `MODEL_PROVIDER` and the matching provider key only when enabling that provider. Changing database credentials after first PostgreSQL startup does not change the existing database user; rotate it inside PostgreSQL instead or recreate the local volume.

### Start and verify

```sh
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail=100 migrations
curl --fail http://localhost:8000/api/v1/health/live
curl --fail http://localhost:8000/api/v1/health/ready
curl --fail --head http://localhost:3000/
```

The migration service must complete successfully before the API can become healthy. Use `docker compose logs backend` for startup/model configuration errors and `docker compose exec postgres psql -U knowledge -d knowledge` for database inspection.

### Optional services

`--profile optional` starts Redis and MinIO. Add the values in `.env` to the backend's supported feature configuration before relying on either service. Verify service availability:

```sh
docker compose --profile optional up -d
docker compose exec redis redis-cli ping
curl --fail http://localhost:9000/minio/health/live
```

MinIO's console is at `http://localhost:9001`. Create or configure the `MINIO_BUCKET` bucket before enabling attachment uploads.

### Backup and reset

```sh
mkdir -p backups
docker compose exec -T postgres pg_dump -U knowledge -d knowledge -Fc > backups/knowledge.dump
docker compose down
```

Restore only into an empty or intentionally replaced database, then use the backend re-index operation if vector data must be reconstructed:

```sh
docker compose up -d postgres
docker compose exec -T postgres pg_restore --clean --if-exists -U knowledge -d knowledge < backups/knowledge.dump
docker compose up -d
```

`docker compose down -v` permanently removes local PostgreSQL, Qdrant, Redis, and MinIO volumes. It is not a routine stop command.

## Base image expectations (without Docker Compose)

Run the backend application with Python/dependency tooling selected by its own manifest, with working directory `backend/` and listener `0.0.0.0:8000`. Run the frontend build/start process selected by its package manifest on `0.0.0.0:3000`. Install database migrations and execute them before the backend. Docker Compose is only the orchestration layer; the same DATABASE_URL, QDRANT_URL, model, CORS, and public API URL settings apply to process managers, VMs, or PaaS runtimes.

## Kubernetes

The target cluster needs:

- Kubernetes 1.29+
- a default persistent-volume provisioner
- nginx ingress controller in namespace `ingress-nginx`
- metrics-server for HPA
- a NetworkPolicy-capable CNI
- cert-manager or a pre-created TLS secret named `knowledge-tls`

Build and publish immutable versioned application images, then set their registry-qualified names:

```sh
docker build -t registry.local/personal-knowledge-agent/backend:1.0.0 ./backend
docker build -t registry.local/personal-knowledge-agent/frontend:1.0.0 ./frontend
docker push registry.local/personal-knowledge-agent/backend:1.0.0
docker push registry.local/personal-knowledge-agent/frontend:1.0.0
```

Before applying, update `k8s/21-backend.yaml` and `k8s/22-frontend.yaml` images to that same registry, and change the public hostname in `01-configmaps.yaml` and `30-ingress.yaml`. The API and UI still listen on 8000 and 3000 internally.

Render secrets without putting them in shell history if possible:

```sh
read -s POSTGRES_PASSWORD
export POSTGRES_PASSWORD DATABASE_URL="postgresql+asyncpg://knowledge:${POSTGRES_PASSWORD}@postgres:5432/knowledge"
read -s SECRET_KEY
read -s BOOTSTRAP_ADMIN_PASSWORD
export SECRET_KEY BOOTSTRAP_ADMIN_PASSWORD BOOTSTRAP_ADMIN_EMAIL="admin@knowledge.local"
make k8s-apply
```

On PowerShell, assign `$env:POSTGRES_PASSWORD`, `$env:SECRET_KEY`, `$env:BOOTSTRAP_ADMIN_EMAIL`, and `$env:BOOTSTRAP_ADMIN_PASSWORD`, build `DATABASE_URL`, run the same `envsubst` step using WSL, or create the Kubernetes Secret with your organization's secret manager. Set optional provider secrets separately when needed. Do not commit `build/k8s/secrets.yaml`.

The Make target applies infrastructure first, waits for PostgreSQL and Qdrant, runs and waits for the migration Job, and only then rolls application Deployments. The manifest set also intentionally excludes the migration Job from the kustomization's normal steady-state resources. To run the equivalent release sequence manually:

```sh
export POSTGRES_PASSWORD SECRET_KEY BOOTSTRAP_ADMIN_EMAIL BOOTSTRAP_ADMIN_PASSWORD
make k8s-render
kubectl apply -f build/k8s/00-namespace.yaml -f build/k8s/secrets.yaml
kubectl apply -f build/k8s/01-configmaps.yaml -f build/k8s/10-postgres.yaml -f build/k8s/11-qdrant.yaml -f build/k8s/40-network-policies.yaml
kubectl -n personal-knowledge-agent rollout status statefulset/postgres --timeout=300s
kubectl -n personal-knowledge-agent rollout status statefulset/qdrant --timeout=300s
kubectl -n personal-knowledge-agent delete job backend-migrations --ignore-not-found
kubectl apply -f build/k8s/20-migration-job.yaml
kubectl -n personal-knowledge-agent wait --for=condition=complete job/backend-migrations --timeout=300s
kubectl apply -f build/k8s/21-backend.yaml -f build/k8s/22-frontend.yaml -f build/k8s/30-ingress.yaml -f build/k8s/31-autoscaling.yaml -f build/k8s/32-disruption-budgets.yaml
```

Then check health:

```sh
kubectl -n personal-knowledge-agent get pods,pvc,ingress
kubectl -n personal-knowledge-agent rollout status deployment/backend
kubectl -n personal-knowledge-agent rollout status deployment/frontend
```

For a rollback, restore the previous image tags and rerun this sequence. Apply a reverse migration only when the migration implementation is explicitly reversible; never downgrade after writes have used a changed schema without reviewing data compatibility.

## Production readiness checklist

- DNS points to ingress and TLS secret is current.
- Secrets come from a vault-backed Secret provider or sealed secret workflow.
- PostgreSQL and Qdrant backup jobs and restore tests are scheduled.
- Resource limits and PVC size have been load-tested.
- Model rate limits, spend limits, and a non-production provider credential are configured.
- Audit logging and dependency/image scanning failures are monitored.
- Application authentication/authorization is enabled in front of document ingestion and query routes.

