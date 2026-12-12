# JobPilot AI

A local-first, AI-assisted job search assistant: it collects software vacancies from public job APIs, ranks them
against your profile, helps prepare factual applications and tracks them. It never submits applications for you.

**Status:** Phases 1–5 (job discovery, profile and matching, application studio, tracking, dashboard) are implemented; Phase 6 has started with interview preparation. See [docs/ROADMAP.md](docs/ROADMAP.md).

| Layer | Stack |
|---|---|
| Frontend | React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Router + Query, Zustand, React Hook Form, Zod |
| Backend | Python 3.11, Flask (flask-openapi3), SQLAlchemy 2, Alembic (Flask-Migrate), Pydantic 2, APScheduler |
| Database | PostgreSQL 16 (SQLite only in automated tests) |
| AI (optional, local) | Sentence Transformers (semantic similarity) + Ollama (requirement extraction, explanations) |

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
pip install -r requirements-ml.txt   # optional: semantic matching (PyTorch, ~1-2 GB)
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

### Your profile and match scores

Every job is scored against your candidate profile (page **My profile**). Create it in the UI, or import a JSON file
(format: [docs/profile_seed.example.json](docs/profile_seed.example.json)). Keep personal files in `data/`, which is
git-ignored:

```bash
flask profile import ../data/profile_seed.json   # create or replace the profile
flask profile export > ../data/profile_backup.json
flask jobs match                                  # score all jobs now (the worker also does this in the background)
```

The worker re-scores jobs automatically when the profile, the weights or a job changes. Scores are computed in
Python, reproducibly; see [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#matching).

**Optional local AI**

- *Semantic similarity:* `pip install -r requirements-ml.txt`. On first use the worker downloads
  `paraphrase-multilingual-MiniLM-L12-v2` (~470 MB) from Hugging Face; after that everything runs offline.
- *Ollama* (requirement extraction and plain-language explanations, button "Analyse with local AI" on a job):
  install from <https://ollama.com>, then `ollama pull qwen3:4b` and keep `ollama serve` running. Profile data is
  only sent to a local Ollama; remote hosts are refused unless `OLLAMA_ALLOW_REMOTE=true`.

Settings → Matching shows whether both are available. Without them, matching uses the rule-based analysis only.

### Application Studio

Open a job and choose **Application Studio** (or open the page from the menu), pick a document type and generate a
tailored CV, a cover letter (English or German) or answers to common application questions. Drafts use only facts
from your profile; anything they cannot know appears as a `[placeholder]`. Edit in the browser (each save is a new
version), then download PDF or Word. JobPilot never sends anything: you submit applications yourself. Add your
e-mail, phone and links on **My profile** so they appear in the document header.

### Tracking applications

On a job page choose **Track application**, or add one by hand on **My applications**. Move cards between the
nine statuses (drag and drop, or the menu on each card), and keep dates, recruiter details, interview notes and
the CV/cover letter versions you sent on the application page. Follow-up, "no answer yet" and interview reminders
appear in the menu and on the dashboard; set the intervals in Settings → Reminders. Nothing is e-mailed.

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
| `DATA_DIR` | no | `<repo>/data` | Uploaded CVs (`uploads/cv/`) and exported documents (`documents/`), random file names |
| `CV_MAX_BYTES` | no | `10485760` | Maximum CV upload size |
| `EMBEDDINGS_ENABLED` / `EMBEDDING_MODEL` | no | `true` / `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Semantic similarity |
| `OLLAMA_URL` / `OLLAMA_MODEL` | no | `http://localhost:11434` / `qwen3:4b` | Local LLM |
| `OLLAMA_TIMEOUT_SECONDS` | no | `180` | Per LLM request |
| `OLLAMA_ALLOW_REMOTE` | no | `false` | Allow a non-local Ollama host (sends profile data there) |
| `MATCHING_BATCH_SIZE` | no | `100` | Jobs scored per worker tick |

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
