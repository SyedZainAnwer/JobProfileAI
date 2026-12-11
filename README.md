# JobPilot AI

A local-first, AI-assisted job search assistant: it collects software vacancies from public job APIs, ranks them
against your profile, helps prepare factual applications and tracks them. It never submits applications for you.

**Status:** Phase 1 (job discovery) is implemented. See [docs/ROADMAP.md](docs/ROADMAP.md).

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Router + Query, Zustand, React Hook Form, Zod |
| Backend | Python 3.11, Flask (flask-openapi3), SQLAlchemy 2, Alembic (Flask-Migrate), Pydantic 2, APScheduler |
| Database | PostgreSQL 16 (SQLite only in automated tests) |
| AI (Phase 2) | Ollama (local LLM) + Sentence Transformers, behind a provider interface |

## Prerequisites

- Python 3.11+ (`python3.11 --version`)
- Node.js 20+ (`node --version`)
- Docker Desktop (for PostgreSQL), or a local PostgreSQL 15+

## First-time setup

```bash
# 1. Configuration
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(48))"   # paste as SECRET_KEY in .env
# set POSTGRES_PASSWORD in .env and the same password inside DATABASE_URL

# 2. Database
docker compose up -d db

# 3. Backend
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
flask db upgrade          # create tables
flask seed                # default job sources + settings (safe to re-run)
flask create-user         # prompts for e-mail and password (min. 10 characters)
cd ..

# 4. Frontend
npm --prefix frontend install
```

## Running (three terminals)

```bash
# Terminal 1: API on http://localhost:5001 (OpenAPI docs: http://localhost:5001/api/docs)
cd backend && source .venv/bin/activate && flask run

# Terminal 2: scheduler worker (executes "Sync jobs now" and the daily collection)
cd backend && source .venv/bin/activate && flask scheduler run

# Terminal 3: web app on http://localhost:5173
npm --prefix frontend run dev
```

Collect jobs once from the command line, without the worker: `flask jobs sync` (or `flask jobs sync --source arbeitnow`).

### Everything in Docker

```bash
docker compose --profile app up -d --build      # db + api + scheduler
docker compose exec api flask create-user
npm --prefix frontend run dev                   # the UI still runs locally and proxies /api to :5001
```

### Without Docker

Use any PostgreSQL 15+ and point `DATABASE_URL` at it, e.g. with Homebrew:

```bash
brew services start postgresql@15
createdb jobpilot
# .env: DATABASE_URL=postgresql+psycopg://<user>@localhost:5432/jobpilot
```

## Tests and checks

```bash
cd backend && source .venv/bin/activate
pytest                    # no network or database server needed
pytest --cov              # with coverage
ruff check . && ruff format --check .

npm --prefix frontend test
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

## Configuration reference (`.env`)

| Variable | Required | Default | Purpose |
|---|---|---|---|
| `SECRET_KEY` | yes | – | Session signing key, ≥ 32 random characters |
| `DATABASE_URL` | yes | `postgresql+psycopg://jobpilot:jobpilot@localhost:5433/jobpilot` | SQLAlchemy URL |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` | for Docker | `jobpilot` / – | Credentials for the Compose database |
| `APP_ENV` | no | `development` | `development`, `production` or `testing` |
| `LOG_LEVEL` | no | `INFO` | Python log level |
| `SESSION_COOKIE_SECURE` | no | `false` | Set `true` when served over HTTPS |
| `CORS_ORIGINS` | no | empty | Only needed if the UI is served from another origin |
| `HTTP_TIMEOUT_SECONDS` / `HTTP_MAX_RETRIES` | no | `20` / `3` | Collector HTTP behaviour |
| `SCHEDULER_TICK_SECONDS` | no | `30` | How often the worker checks for queued/due runs |

## Backup and restore

```bash
# Backup (Docker database)
mkdir -p backups
docker compose exec -T db pg_dump -U jobpilot -d jobpilot -Fc > backups/jobpilot-$(date +%F).dump

# Restore into an empty database
docker compose exec -T db pg_restore -U jobpilot -d jobpilot --clean --if-exists < backups/jobpilot-YYYY-MM-DD.dump
```

`backups/` is git-ignored. Store backups encrypted if you copy them elsewhere: they will contain your CV data from Phase 2.

## Job sources and terms

- **Arbeitnow** – public API, no key. Its terms require a link back to Arbeitnow.com (shown in the UI) and allow
  revoking access at any time. Personal, non-commercial use.
- **Greenhouse job boards** – public, documented board API (`boards-api.greenhouse.io`). Board tokens are editable in
  Settings. Recruiter contact metadata in responses is discarded, never stored.
- **Bundesagentur für Arbeit** – not enabled. There is no official API; see [docs/DECISIONS.md](docs/DECISIONS.md).

LinkedIn, StepStone and similar sites are not scraped.

## Documentation

- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) – components, data flow, design rules
- [docs/DATABASE.md](docs/DATABASE.md) – schema
- [docs/API.md](docs/API.md) – REST API (live OpenAPI at `/api/docs`)
- [docs/ROADMAP.md](docs/ROADMAP.md) – phases and progress
- [docs/DECISIONS.md](docs/DECISIONS.md) – technical decisions
- [CLAUDE.md](CLAUDE.md) – conventions for AI-assisted development
