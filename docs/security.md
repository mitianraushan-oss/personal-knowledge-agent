# Security

## Trust boundaries and data

The frontend is untrusted presentation code. The backend is the enforcement point for authentication, authorization, request validation, source access, rate limiting, and model/tool permissions. PostgreSQL, Qdrant, Redis, and MinIO must not be internet-accessible. TLS is terminated at ingress in Kubernetes; Compose is intended for a trusted development machine.

Knowledge documents may contain confidential employment, customer, security, or product information. Classify content before ingestion, propagate source ACLs into document metadata, filter retrieval by the requesting identity, and log access without logging document bodies or secrets. An LLM answer is not an authorization boundary: permissions must be applied to retrieval results and source documents first.

## Secrets

- Copy `.env.example`; never modify or commit it with a real key.
- Use a unique PostgreSQL password and MinIO root password for each environment.
- Store Kubernetes secrets in an external secret manager. The checked-in `secrets.example.yaml` only documents required keys and is unsuitable for direct application.
- Rotate model and database credentials without baking them into images.
- Set `SECRET_KEY` and bootstrap administrator credentials to unique, high-entropy values.
- Limit provider keys to the models and monthly spend needed by this application.
- Remove rendered `build/k8s/secrets.yaml` immediately after applying, or store it in an encrypted release system.

## Network and workloads

Kubernetes begins with default-deny ingress and egress. The supplied ingress allows only UI/API traffic, backend access to data stores, migrations to PostgreSQL, and DNS plus backend HTTPS egress. If the ingress controller uses a namespace or label other than `ingress-nginx`, update the policies and the expected namespace selector.

Application containers run without privilege escalation and drop Linux capabilities. Pin image digests in a regulated production environment, scan images at build and deployment, and enable signature verification/admission controls. Keep the frontend `NEXT_PUBLIC_*` variables non-secret: anything under that prefix can be delivered to a browser.

## Input, prompt, and retrieval safety

Treat uploaded files and indexed text as untrusted. Enforce MIME type, extension, decompression limit, maximum file size, chunk count, and total request size at both ingress and backend. Disable arbitrary URL fetching unless the fetcher has an allowlist, DNS/IP validation, redirect controls, and SSRF protection.

Documents can contain instructions attempting to override system behavior. The backend must separate retrieved content from system instructions, restrict model tools to explicit operations, and never execute retrieved code, SQL, shell commands, or URLs. For generated answers, preserve source IDs and test that unsupported claims are not presented as facts.

## Operational controls

- Require authenticated access and least-privilege roles for ingest/delete and administration.
- Add idempotency keys to asynchronous ingestion so retries do not duplicate vectors.
- Rate-limit expensive queries and uploads per tenant and identity.
- Set request, database, Qdrant, and provider timeouts; cap output tokens.
- Retain security/audit events according to policy while redacting tokens, prompts, and protected content.
- Encrypt volumes and backups at rest and audit backup access.
- Use immutable versioned images and record image digest, migration version, and configuration revision for every release.
- Review the security workflow on every pull request and triage HIGH/CRITICAL findings before release.

## Incident response

1. Contain by scaling the backend to zero or restricting ingress; preserve pods and logs for evidence.
2. Revoke exposed provider, registry, MinIO, or database credentials and rotate the rendered Kubernetes Secret.
3. Identify affected source documents, tenants, and API callers using audit records.
4. Restore PostgreSQL and re-index Qdrant from trusted originals; compare source and vector counts.
5. Patch dependencies/images, rescan, and only then redeploy an immutable revision.
6. Record impact, timeline, root cause, and corrective actions without copying secret values into tickets.

Report suspected vulnerabilities privately to the repository maintainers. Do not publish active exploit details before coordinated remediation.

