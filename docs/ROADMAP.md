# Roadmap

Legend: ✅ done · 🟡 partly done / needs verification · ⬜ not started

## Phase 1 – Foundation and job discovery 🟡

| Task | Status |
|---|---|
| Repository, docs, Docker Compose, gitignore | ✅ (`.env.example` must be created by hand, see README) |
| Flask app factory, config, error envelope, OpenAPI | ✅ |
| Auth (single user, session, CSRF, throttling) | ✅ |
| Models + initial migration | ✅ (verified on SQLite; PostgreSQL DDL reviewed offline) |
| Arbeitnow collector | ✅ (fixture-tested; live run pending) |
| Greenhouse collector + configurable boards | ✅ (fixture-tested; live run pending) |
| Normalisation (HTML, location, work mode, type, seniority, language) | ✅ |
| Duplicate detection (same source, URL, cross-source fuzzy) | ✅ |
| Sync service, queue, advisory lock, run records | ✅ |
| Scheduler worker (daily, catch-up, interrupted-run recovery) | ✅ |
| Jobs API (filters, sort, pagination, facets, detail) | ✅ |
| Frontend: shell, login, Discover, detail, Settings, dashboard preview | ✅ |
| Backend tests (110) / frontend tests (22) | ✅ |
| **Acceptance: real jobs visible locally** | 🟡 needs a live run on the developer machine |

## Phase 2 – Candidate profile and AI matching 🟡

| Task | Status |
|---|---|
| Profile model, API and editor (skills with optional levels, experience, education, projects, languages, preferences, exclusions) | ✅ |
| Profile import/export (`flask profile import/export`); personal seed kept in git-ignored `data/` | ✅ |
| CV upload (PDF), text extraction (PyMuPDF), skill/language suggestions | ✅ |
| Rule-based requirement extraction (skills required/optional, years, degree, languages, graduate signals) | ✅ |
| Semantic similarity with Sentence Transformers (optional install) | 🟡 implemented and tested with a fake embedder; calibration to verify with the real model |
| Weighted, explainable scoring (35/25/15/15/10, configurable), confirmed/partial/missing/mismatch | ✅ |
| Ollama requirement extraction + match explanation, grounded and schema-validated | 🟡 tested with mocked responses; needs a run against a real model |
| Worker scoring in the background; CLI `flask jobs match` | ✅ |
| Ranking and filters (score, salary, technology, recommendation, graduate-friendly), saved jobs, overrides | ✅ |
| Backend tests (194) / frontend tests (41) | ✅ |
| **Acceptance: real jobs compared with the real profile** | 🟡 needs `flask db upgrade`, `flask profile import`, a worker run on the developer machine |

## Phase 3 – Application Studio ⬜

Master CV, templates (Frontend, Full-Stack, Software Engineer), tailored CV, cover letters (EN/DE), answers,
editing, DOCX/PDF export, immutable document versions.

## Phase 4 – Application tracking ⬜

Applications, Kanban board, event timeline, reminders, follow-ups, document links.

## Phase 5 – Dashboard and analytics ⬜

Statistics, charts, AI insights (clearly separated from facts).

## Phase 6 – Improvements ⬜

More sources (Lever, Bundesagentur if usable), interview preparation, company research, salary benchmarking.
