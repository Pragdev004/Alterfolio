# Self-hosting Alterfolio V2

Status: files written, **not built or run by the author** (Docker was not installed on the development machine). Treat the first
`docker compose up --build` as the real test and report what breaks.

## Read this first
- There is **one local user and no login**. Anyone who can reach the web port can read and change the ledger. The compose file binds the
  web port to `127.0.0.1` only. Put your own access control in front before exposing it anywhere else.
- Educational, not financial advice. No hosting plan or free-tier limit is claimed here: check your host's current terms.

## Start
```
cp .env.example .env          # set POSTGRES_PASSWORD
docker compose up --build     # open http://127.0.0.1:8080
docker compose --profile ollama up --build   # also runs a local Ollama server
```
- `db`: `pgvector/pgvector:pg16`; `deploy/init-pgvector.sql` creates the `vector` extension, which migration 0003 requires to exist.
- `backend`: Python 3.12, pinned from `backend/constraints.txt`; runs `alembic upgrade head`, then uvicorn on 8000 (internal only).
- `web`: Vite build served by nginx; API paths are forwarded to `backend`. `/overview`, `/sources` and `/audit` are both screens and
  API paths, so nginx (and the Vite dev server) decide by `Accept`: a page load gets the app, a fetch gets the backend.

## The model, without leaving your machine
Default is the offline template (`AI_PROVIDER=none`). With the `ollama` profile, pull a model once
(`docker compose exec ollama ollama pull llama3.2:3b`), then open Copilot, Model, and pick it. No key and no consent are needed
for a local model. A hosted model needs your key (kept in process memory, gone on restart) and one consent click.

## Data
Your ledger lives in the `dbdata` volume. Back it up with `docker compose exec db pg_dump -U alterfolio alterfolio > backup.sql`.
Market data comes from Yahoo through the backend, so the backend container needs outbound internet.

## Reference data
The backend mounts `backend/data/reference` read-only. Fetch on the host (needs `pip install -c constraints.txt -e ".[ingest]"`):
`python scripts/fetch_reference.py --corporate-actions --index-bars` and `python scripts/fetch_fundamentals.py`. Candidates in
`config/corporate_actions_candidates.toml` are never applied until you copy them into `ledger_corporate_actions.toml`.
Without these files the Nifty baseline and statement facts are reported as unavailable. CAS import needs the `cas` extra in the image.

## Verified on the development machine (2026-12-03)
Real PostgreSQL 16.2 + pgvector (migrations to 0006, full suite) and a real browser against the real backend through the Vite proxy.

## Not verified
Docker build and run; nginx rules; the Ollama profile (including a pack round trip against a real local model); a real CAS PDF.
