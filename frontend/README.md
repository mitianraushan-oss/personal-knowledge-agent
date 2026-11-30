# Personal Knowledge Agent frontend

Next.js App Router dashboard for the Personal Knowledge Agent FastAPI service.

## Run

```sh
cp .env.example .env.local
npm install
npm run dev
```

Defaults target `http://localhost:8000/api/v1`. Set `NEXT_PUBLIC_API_URL` and
`NEXT_PUBLIC_API_PREFIX` for another deployment. Add a backend bearer token in
**Settings**; it is stored in browser local storage and never embedded in the
build.

## API contract

The client uses `/chat`, `/search`, `/documents`, `/documents/upload`,
`/graph`, `/timeline`, `/sources`, `/analytics`, and `/health/ready`. Chat supports
SSE/JSONL delta fields (`delta`, `content`, `answer`, or `text`) and citation
metadata. Standard FastAPI validation error details are displayed.

## Validate and deploy

```sh
npm test
npm run lint
npm run build
```

The multi-stage `Dockerfile` produces a Next.js standalone image exposing port
3000.
