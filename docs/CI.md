# Local containers and CI

Khojra's Compose setup is a **local fictional-data demo**. It runs PostgreSQL 17, migrates the schema, imports the 14 fictional fixtures, serves the Python API, and serves the built React app through Nginx. Only the web port is exposed, on `127.0.0.1:5173`. It does not call a jobs provider or download an embedding model.

## Run locally with Docker

Docker Desktop with Compose is required for this optional path. From the project root, create an ignored `.env` once with a URL-safe local database password:

```powershell
if (-not (Test-Path .env)) {
    "KHOJRA_DB_PASSWORD=$([guid]::NewGuid().ToString('N'))" | Set-Content .env
}
docker compose up --build --detach
docker compose ps
```

Open <http://127.0.0.1:5173>. The proxied health endpoint is <http://127.0.0.1:5173/api/health>. The one-shot `init` container applies migrations and imports fictional fixtures idempotently before the API starts.

```powershell
docker compose logs --follow backend web
docker compose down
```

`docker compose down` preserves the named PostgreSQL volume. Keep the same ignored `.env` between starts because the password is set when the volume is first initialized. Removing the volume deletes saved profiles and jobs.

The API mounts an existing `local_data/models` cache read-only. Keyword search works without it. Semantic and hybrid modes need the pinned BGE model already present there and a separate embedding rebuild in the container:

```powershell
docker compose exec backend python -m backend.app.rebuild_embeddings
```

A missing model or embeddings produce an explicit error. Compose does not fetch a model. `.dockerignore` excludes the cache, local credentials, virtual environments and installed packages from image build contexts. The database and API are reachable only inside the Compose network; the browser uses Nginx's same-origin `/api` proxy.

## GitHub Actions

`.github/workflows/ci.yml` runs on pushes, pull requests and manual dispatch:

| Check | What it verifies |
| --- | --- |
| Backend | Python formatting and the pytest suite against a PostgreSQL 17 service. Tests use fictional fixtures and mock inference. |
| Frontend | TypeScript/build and Playwright checks in Chromium with mocked API responses. |
| Container smoke | Builds both images, starts Compose with a disposable database, then checks health, profile editing, keyword matches, saved jobs, reset and the 12 visible fictional internships through the web proxy. |

CI sets live import and scheduling to false, keeps Hugging Face offline, supplies no JSearch key and never runs the explicit model download or embedding rebuild. The CI database password is a fixed disposable value used only inside the temporary runner. The browser checks block external hosts.

This machine currently has no Docker runtime, so the images and Compose startup cannot be run locally here. A successful GitHub Actions container smoke check is needed before treating container startup as verified. These containers use anonymous local demo sessions and are not a public deployment or production authentication setup.
