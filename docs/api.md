# API and Integration Contract

The API is served by the backend on port 8000. In Kubernetes, nginx exposes it below `/api`; the checked-in deployment uses the internal DNS name `https://knowledge.local`. Local clients use `http://localhost:8000`. Once the implementation is running, its OpenAPI document and interactive reference at the backend's documented `/docs` route are authoritative for request models and error codes.

## Transport conventions

- Send JSON as `application/json; charset=utf-8`.
- Require TLS outside local development.
- Authenticate using the method configured by the backend, and send no credentials to the browser-visible frontend URL.
- Use an `Idempotency-Key` for retried ingestion requests when supported by the implemented ingestion endpoint.
- Generate a request/correlation ID and propagate a `X-Request-ID` response header for support traces.
- Return structured errors; clients must not parse free-form error text.

## Health

`GET /api/v1/health/live` is used for liveness and `GET /api/v1/health/ready` for readiness. Liveness is intentionally inexpensive. Readiness verifies the database and reports Qdrant and model-provider status. Avoid putting external provider calls in liveness.

```sh
curl --fail http://localhost:8000/api/v1/health/live
curl --fail http://localhost:8000/api/v1/health/ready
```

## Document payload

The realistic fixture in `sample-data/documents.json` establishes the integration data shape: `id`, `title`, `source`, `content`, and `metadata`. IDs are stable for re-ingestion, `source` names an auditable origin, and metadata includes classification and ISO-8601 timestamps. Validate the concrete ingestion route and schema against the backend's OpenAPI output before scripting imports.

Example record:

```json
{
  "id": "runbook-incident-response",
  "title": "Incident Response Runbook",
  "source": "internal/runbooks/incident-response.md",
  "content": "Check recent deployments and dependency health before applying changes.",
  "metadata": {
    "department": "Platform Engineering",
    "classification": "internal",
    "tags": ["operations", "incident-response"]
  }
}
```

Never infer a tenant or ACL from the request body alone. The backend associates indexed records with the authenticated principal and applies the same filter during retrieval.

## Query integration

Use the question/query endpoint exposed in the live OpenAPI reference. A retrieval query should include:

- the user's question as bounded text;
- tenant/workspace selection derived from authentication;
- optional collection or tag filters that the server validates; and
- a request ID for tracing.

Successful answers should contain the answer text, source identifiers, and retrieval metadata sufficient to verify grounding. A client must display a clear empty-retrieval state rather than convert a no-match response into a model-generated answer.

## Errors and retries

| Status | Meaning | Client action |
| --- | --- | --- |
| 400 | Malformed input or validation failure | Correct the request; do not retry unchanged |
| 401 | Missing or invalid authentication | Obtain credentials again |
| 403 | Authenticated but not permitted | Display access error; do not retry |
| 404 | Unknown record/resource | Stop or verify identifier |
| 409 | State conflict or duplicate stable ID | Fetch existing state before choosing an overwrite strategy |
| 422 | Schema/field validation failure | Correct fields reported in response |
| 429 | Rate or provider quota limit | Retry after server-provided delay with backoff and jitter |
| 500 | Internal error | Record request ID and retry only bounded, safe operations |
| 503 | Required dependency unavailable | Retry with bounded exponential backoff |

Set client timeouts. Retrieval requests may legitimately take longer than health calls, but should still fail within an explicit application deadline. Never retry a non-idempotent operation indefinitely.

## Versioning and compatibility

Keep schema and route compatibility within a major application release. Add response fields compatibly, version breaking route shapes, and deploy forward-compatible schema migrations before rolling writers. Before release, export the OpenAPI schema and diff it in CI; do not hand-maintain a second endpoint schema that can drift from the implementation.

