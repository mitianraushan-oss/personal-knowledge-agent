# Personal Knowledge Agent

A container-ready knowledge ingestion and retrieval application. The root deployment contract is intentionally backend- and frontend-tooling agnostic: application images expose the backend on port **8000** and the frontend on port **3000**. PostgreSQL is the metadata store and Qdrant is the vector store. Redis and MinIO are opt-in infrastructure for caching and durable object storage.

## Quick start

Requirements: Docker Engine 24+ with Compose v2. The backend and frontend directories must provide their own `Dockerfile` and implementation.

```sh
cp .env.example .env
# Edit .env: replace development passwords and provide OPENAI_API_KEY.
docker compose up --build -d
docker compose ps
curl --fail http://localhost:8000/api/v1/health/live
curl --fail http://localhost:3000/
```

Open `http://localhost:3000`. Interactive backend docs are available through the backend's OpenAPI route. Stop the stack with `docker compose down`; add `-v` only when deliberately deleting local data.

To enable Redis and MinIO:

```sh
docker compose --profile optional up -d
```

The schema initialization container runs before the API starts by invoking the backend's `init_db` operation. Replace this command with the application's dedicated migration runner when one is introduced; keep the dependency ordering so the API is never started against an uninitialized schema.

## Local development (without Docker)

Once set up (steps below), start and stop everything on Windows with:

```powershell
.\start-local.ps1      # or double-click start-local.cmd; API on :8100, UI on :3100
.\start-local.ps1 -Rebuild   # after frontend changes (the API URL is fixed at build time)
.\stop-local.ps1
```

The script opens the API and UI in two windows, waits until both respond, and opens the browser.

Requirements: Python 3.11+ and Node.js 22+. Without Docker, the backend uses SQLite and keeps the
vector index in process memory, rebuilding it from stored chunks on every startup.

```powershell
# Backend (API on http://localhost:8000, docs at /docs)
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
# Create backend\.env containing, for example:
#   DATABASE_URL=sqlite+aiosqlite:///./knowledge.db
#   SECRET_KEY=<at least 32 random characters>
#   BOOTSTRAP_ADMIN_EMAIL=admin@example.com
#   BOOTSTRAP_ADMIN_PASSWORD=<a strong password>
#   QDRANT_URL=
#   EMBEDDING_MODEL=deterministic
#   CORS_ORIGINS=http://localhost:3000
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# Frontend (UI on http://localhost:3000), in a second terminal
cd frontend
npm install
$env:NEXT_PUBLIC_API_URL = "http://localhost:8000"   # inlined at build time
npm run build
npx next start -p 3000
```

On bash, activate with `. .venv/bin/activate` and use `NEXT_PUBLIC_API_URL=http://localhost:8000 npm run build`.
Sign in on the **Settings** page using the bootstrap admin, or use **Create account** there
(passwords need at least 10 characters). `CORS_ORIGINS` accepts a comma-separated list or a JSON array.
Set `EMBEDDING_MODEL=bge-large` after installing `.[embeddings]` for semantic embeddings (use
`bge-base` or `bge-small` for lower memory use), and set
`MODEL_PROVIDER` with its API key (for example `openai` with `OPENAI_API_KEY`) for generated answers.
`MODEL_PROVIDER=claude-cli` instead runs the locally installed, logged-in Claude Code CLI (`claude -p`,
with tools disabled), so answers use your Claude subscription. It is for personal local use only (not
in containers), adds a few seconds per answer, and counts against your subscription's usage limits.
Optional settings: `CLAUDE_CLI_PATH`, `CLAUDE_CLI_MODEL` and `CLAUDE_CLI_TIMEOUT_SECONDS`.

Tests and checks:

```sh
cd backend && python -m ruff check . && python -m pytest
cd frontend && npm run lint && npm test && npm run build
```

## Useful commands

```sh
make setup
make build
make up
make logs
make validate
make sample
```

Use a POSIX shell for Make targets. On PowerShell, invoke the underlying `docker compose` commands directly.

## Configuration

`.env.example` lists every Compose variable and marks which values must be replaced. Never commit `.env`, private model keys, or rendered Kubernetes secrets. Provider credentials are supplied at runtime and are never embedded in images.

## Deployment

For local operation and storage details, see [installation](docs/installation.md). For production architecture, security controls, and API conventions, see [architecture](docs/architecture.md), [security](docs/security.md), and [API](docs/api.md).

Kubernetes manifests in `k8s/` provide namespace isolation, stateful data stores, migration ordering, independent frontend/backend services, ingress, scaling, disruption budgets, and network policy. They target nginx Ingress and require a storage class, metrics-server, and a CNI that enforces NetworkPolicy.

## Data

`sample-data/documents.json` contains realistic non-sensitive records suitable for development ingestion and retrieval tests. Keep real customer, personnel, and secret material out of test fixtures.

## Validation

```sh
cp .env.example .env
docker compose config --quiet
kubectl kustomize k8s
```

CI also builds images and runs available application tests, while the security workflow scans tracked content, dependency locks, and application images.

