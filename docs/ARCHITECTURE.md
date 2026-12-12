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
| `interview/` | Interview preparation: content model, rule-based questions, optional AI practice answers |
| `analytics/` | Dashboard helpers: job categories from titles, rule-based suggestions, AI summary |
| `studio/` | Application documents: content model, templates, rule-based builder, AI fact check, DOCX/PDF export |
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

## Matching

Flow per job (worker: `matching_service.refresh_stale()` each idle tick; CLI: `flask jobs match`):

1. **Requirements** (`app/matching/requirements.py`): rule-based extraction from the plain-text description.
   Section headings decide required vs. nice-to-have skills; benefits sections are ignored. Years of experience,
   degree level, languages (with CEFR level where stated), responsibilities and graduate-friendliness are
   extracted only when present. A German description without explicit language requirements implies German
   (flagged as *inferred*). Skills come from a dictionary of canonical skills with aliases (`skills.py`).
2. **Semantic similarity** (optional, `semantic.py`): profile and job are split into short chunks (experience
   bullets, project descriptions; requirement/task lines). For each job chunk the closest profile chunk is found;
   the mean is calibrated to 0..1. The closest profile chunks are shown as "your most relevant experience".
3. **Scoring** (`scoring.py`, pure functions): five weighted categories (default 35/25/15/15/10, configurable).
   Each category consists of components with a status: *confirmed*, *partial*, *missing* (not stated) or
   *mismatch*. Missing components are left out; a category without information is left out of the overall score.
   `coverage` = share of the weight backed by information. Adjustments, each shown to the user:
   - little information pulls the score part of the way towards neutral (50) and prevents "strong match";
   - an unmet stated requirement (country, required language level, degree, enrolment) caps at 59 ("possible");
   - a posting in a language you speak below B1 caps at 74 ("good");
   - excluded technologies/companies/keywords cap at 39 ("low priority").
   Recommendation: ≥75 strong, ≥60 good, ≥45 possible, else low. The user can override it; the override survives
   recomputation.
4. **Caching**: `job_matches.profile_signature` hashes profile, weights, scoring/rules version, embedding model and
   the current month; a match is recomputed when that or the job content changes. The web process never loads the
   embedding model: when it scores a job on demand it reuses a still-valid semantic value or marks the match
   `pending` for the worker.

**LLM (optional, on demand)** – `POST /jobs/{id}/analyze` asks Ollama (`app/ai/`) to (a) extract requirements and
(b) explain the computed match. The job description is wrapped in `<job_posting>` tags and declared untrusted;
answers must match a JSON schema and every value is grounded against the job text (skills not found in the posting,
years not mentioned, etc. are dropped). The explanation prompt contains only the computed facts, not the raw posting.
The LLM never sets scores. If Ollama is down, everything else keeps working.

**CV upload** – PDF (magic bytes, ≤ 15 pages, PyMuPDF) or DOCX (zip with `word/document.xml`, ≤ 40 MB unpacked,
python-docx), ≤ 10 MB, stored unchanged as `DATA_DIR/uploads/cv/<random>.<ext>` (mode 600). Skills/languages found in the CV but not in the profile are *suggested*;
nothing is added without the user's confirmation.

## Application Studio

`document_service.generate()` builds a draft in `app/studio/builder.py` from three inputs only: the profile, the
job's title/company/city and the skill names and tasks from the job analysis. The raw job description is not used.

- **Tailored CV** – the template (`studio/templates.py`) fixes section order and skill grouping. Skills the job
  asks for come first; technologies from roles/projects are added only when the job asks for them; bullets and
  projects are ranked by overlap with the job's skills; job skills the candidate does not have are reported as a
  warning, never added. Tailoring is selection and order, not rewriting.
- **Cover letter / answers** – sentences assembled from facts (current role, study with expected graduation,
  matched skills with the highlight that shows them, a relevant project, languages with level, start date).
  What the profile cannot know (why this company, salary if unset, start date if unset) becomes a `[placeholder]`.
  Approval is refused while placeholders remain.
- **Optional AI** (`studio/ai.py`) – Ollama rewrites only prose (CV summary, letter body, two answers) from a
  curated facts JSON. `studio/factcheck.py` removes every sentence that names a technology the candidate cannot
  claim, contains a number that is not in the facts, overstates a language level, or contains a link; each
  removal is listed in the document's warnings. Structure, dates, contact data, salary and start date always
  come from the rules.
- **Versions** – every generate and every saved edit inserts a new row; content is never updated. Exports are
  rendered on first download (`studio/export.py`: python-docx; PyMuPDF `Story` for PDF, text escaped) and kept
  under `DATA_DIR/documents/` (mode 600).
- **Human in the loop** – nothing is submitted or e-mailed. "Approved" is a mark for the user.

## Application tracking

`application_service` owns the board. Moving a card renumbers the target (and source) column, so `position` is
always 0..n-1 per status. A status change adds one timeline event: the specific one where it exists (*applied* →
application submitted, *recruiter screening* → recruiter contacted, *offer*, *rejected*, *withdrawn*), otherwise
"status changed" with from/to. Linking a document version, scheduling an interview and generating a document for a
tracked job are recorded too.

**Reminders** are derived from the application's state after every change (`sync_reminders`): while *applied* a
follow-up (default 7 days) and a "no answer yet" review (21 days); your own follow-up date; 24 h before the next
interview. Each has an `auto_key`; open automatic reminders that no longer apply are removed, done ones are kept,
rejected/withdrawn applications have none. Date-based reminders fire at the configured local hour (IANA time zone,
`tzdata` package so slim containers work). Reminders are shown in the app (menu badge, dashboard, application page);
nothing is e-mailed. Marking a follow-up done adds "Followed up" to the timeline.

## Dashboard and analytics

`dashboard_service.stats(range)` computes everything on request from the existing tables (no cache, no new table):
job counts describe the current state, application counts the selected period. Applications are reduced to facts
once (statuses reached, including those in the timeline, so an application that was rejected after an interview
still counts as interviewed), then aggregated for the tiles and charts.

Three kinds of content are kept apart (D26): **statistics** (counted), **suggestions** (fixed rules in
`analytics/insights.py`, each with its basis) and the optional **AI summary** (`analytics/ai_summary.py`, local
Ollama, aggregate numbers only, fact-checked, not stored). The frontend labels them "Derived from your data" and
"AI-generated". Charts are hand-written components with a table view (D25); the period filter keeps the previous
numbers visible (dimmed) while the next period loads.

## Interview preparation

`interview_service.generate(application)` builds a `JobContext` (from the job's analysis, or from the application's
stored description for manual applications), then `interview/builder.py` creates the questions: introduction and
motivation, one experience question per required skill you have (with the best matching highlight from your
profile), the posting's main tasks, common technical questions for matched skills, gap questions for required
skills you lack, and three behavioural questions. Optional AI practice answers reuse the Studio's facts and fact
check (D29). Notes are saved per question key on blur and kept when the preparation is rebuilt.
