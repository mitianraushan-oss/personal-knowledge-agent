# Architecture

## Request and ingestion flows

The browser connects to the frontend on port 3000. The frontend calls the backend on port 8000 directly in development or through the same-origin `/api` ingress route in Kubernetes. The backend owns validation, document ingestion, embeddings, retrieval, and answer construction.

1. An ingestion request enters the backend with document text and source metadata.
2. The backend normalizes and chunks content, persists document/source state in PostgreSQL, and writes embeddings and chunk payloads to Qdrant.
3. A query is embedded and searched in Qdrant. The backend loads canonical metadata from PostgreSQL and composes a source-attributed answer.
4. A hosted model may receive question and retrieved context over TLS. It must never receive database credentials or unrelated indexed documents.

PostgreSQL is the durable system of record. Qdrant is derived and must be treated as rebuildable from source records or retained original objects. Redis (optional) is a cache only. MinIO (optional) stores original attachments; otherwise, objects must be retained by an equivalent external durable store.

## Components

| Component | Port | Persistence | Availability |
| --- | ---: | --- | --- |
| Frontend | 3000 | None | Horizontally scalable stateless pods |
| Backend | 8000 | None | Horizontally scalable after migrations complete |
| PostgreSQL | 5432 | 20 GiB PVC in Kubernetes | Single primary; use an operator/managed service for production HA |
| Qdrant | 6333/6334 | 20 GiB PVC in Kubernetes | Single node here; distributed Qdrant is a separate production design |
| Redis (optional) | 6379 | Local append-only volume | Best-effort cache; not on the critical path |
| MinIO (optional) | 9000/9001 | Local object volume | Development only as configured |

## Deployment boundaries

Compose isolates databases on the `backend` network and the browser-facing frontend on the `frontend` network; the API bridges them. Kubernetes uses a default-deny namespace policy with explicit API-to-datastore, ingress-to-application, migration, and DNS paths. Egress on TCP/443 permits the backend's hosted model calls; constrain it further with egress gateways or provider IP/FQDN controls in regulated environments.

Kubernetes Deployments expose only ClusterIP Services. nginx Ingress terminates TLS and routes `/api` to the backend and all other traffic to the frontend. Liveness checks detect dead processes; readiness checks prevent traffic from reaching starting instances. HPA uses CPU; workloads with bursty model latency should add request-rate or queue-depth scaling when metrics are available.

## Data lifecycle and recovery

Back up PostgreSQL with `pg_dump` (logical) plus provider snapshot/versioned backups. Snapshot Qdrant and retain source documents separately. Test restores into an isolated environment at least quarterly. A point-in-time database restore does not automatically restore Qdrant; re-index after recovery and compare document counts.

Schema initialization is applied by the one-shot migration Job using the backend's `init_db` operation. Replace that command with a dedicated migration tool for non-additive schema changes. Scale down or pause old writers only for a migration that the backend's release notes explicitly marks non-backward-compatible. Kubernetes Jobs do not rerun automatically on an apply with an unchanged immutable template; delete the completed job before redeploying a new migration revision, then wait for completion.

## Failure behavior

- If Qdrant is unavailable, ingestion and retrieval cannot succeed; fail visibly rather than returning ungrounded generated text.
- If PostgreSQL is unavailable, reject requests and preserve Qdrant as read-only data, not an alternate database.
- If a model provider fails, preserve the submitted job/document and return a retryable service error.
- If Redis or MinIO is enabled, verify the corresponding application feature is either optional or reports a clear dependency error; cache loss alone must not lose data.

