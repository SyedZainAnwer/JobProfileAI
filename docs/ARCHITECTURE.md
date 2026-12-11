# Architecture

JobPilot AI is a **modular monolith** with three runtime processes and no external paid services.

```
 Browser (React SPA, :5173)
     │  /api/v1/*  (Vite dev proxy → same origin, session cookie)
     ▼
 Flask API (:5001) ──► services/ ──► models/ ──► PostgreSQL (:5433)
                                                   ▲
 Scheduler worker (`flask scheduler run`) ─────────┘
     │ every 30 s: heartbeat → run queued sync → start scheduled sync if due
     ▼
 collectors/ (Arbeitnow, Greenhouse) ──HTTPS──► public job APIs

 Phase 2+: ai/ provider interface ──► Ollama (host :11434) + Sentence Transformers (in-process)
```

## Backend modules

| Module | Responsibility |
|---|---|
| `api/` | HTTP only: auth guard, CSRF, validation (flask-openapi3 + Pydantic), envelopes, error handlers |
| `schemas/` | Pydantic request/response models (also generate the OpenAPI spec at `/api/docs`) |
| `services/` | Business logic: sync orchestration, dedup, job queries, settings, auth |
| `collectors/` | One class per source: `fetch()` yields raw listings, `normalize()` returns `NormalizedJob` |
| `normalization/` | Source-independent parsing (HTML→text, location, work mode, employment type, seniority, language) |
| `models/` | SQLAlchemy models (portable: JSONB/JSON, VARCHAR enums, UTC datetimes) |
| `tasks/` | Scheduler worker |

## Job discovery flow ("Job Discovery Agent")

1. `POST /api/v1/jobs/sync` creates a `collection_runs` row with status `queued` (idempotent: returns the active run
   if one exists) and returns `202`.
2. The worker's tick picks the oldest queued run, takes the **sync lock** (PostgreSQL advisory lock; released
   automatically if the process dies) and marks it `running`.
3. For each enabled source: `fetch()` → `normalize()` → relevance filter (title keywords, country) →
   `dedup_service.upsert_job()` → batch commit every 50 listings.
4. Per-source results go to `collection_run_sources`; the run becomes `success`, `partial` (some sources or pages
   failed) or `failed`. Jobs already stored are never removed when a source fails.
5. After a fully successful source run, jobs not seen for `inactive_after_days` become `is_active = false`.

Scheduled runs: the tick starts a run when `auto_sync_enabled` and the last run started more than `interval_hours`
ago (failed runs retry after 1 h). Runs left `running` by a crashed worker are marked failed on worker start-up.

## Duplicate detection

| Case | Rule | Result |
|---|---|---|
| Same source + external ID | unique constraint | update the existing row (`updated` / `unchanged` via content hash) |
| Same application URL | exact match | new row with `duplicate_of_id` |
| Other source, same normalised company + same city | identical fingerprint or title similarity ≥ 95 (RapidFuzz) | new row with `duplicate_of_id` |
| Same company, different city or clearly different title | – | separate vacancy |

Duplicates are flagged, never merged or deleted, and hidden from lists by default.

## Security model

- Single user, password hash (Werkzeug scrypt), created via `flask create-user`.
- Session cookie: HttpOnly, SameSite=Lax, 7-day lifetime; session ID regenerated on login.
- CSRF: per-session token returned by `/auth/login` and `/auth/me`, required as `X-CSRF-Token` on unsafe methods.
- Failed-login throttling (5 per 15 min per client address).
- All `/api/v1` routes require login except `/health` and `/auth/login`.
- Validation errors never echo submitted values.
- External content (job descriptions) is stored as text and rendered as plain text; links are restricted to http(s).
- Collectors keep an allow-list of payload fields (Greenhouse recruiter metadata is dropped).
- Logs contain IDs, counts and error types only.

## Frontend

Feature folders (`features/jobs`, `features/settings`, …) contain pages, components and TanStack Query hooks.
`services/api` is the only place that calls `fetch`. Filters live in URL search params (validated with Zod), so
views are shareable and survive reloads. Theme tokens are CSS variables with light and dark values.

## Planned AI layer (Phase 2)

`app/ai/` will expose `LLMProvider` (Ollama implementation, fake for tests) and `EmbeddingProvider`
(Sentence Transformers). Model names come from configuration. All LLM outputs are parsed into Pydantic schemas;
invalid output falls back to rule-based results. If Ollama is unavailable, scoring still works (embeddings and
rules), and only explanations and generated text are disabled.
