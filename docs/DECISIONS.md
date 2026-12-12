# Technical decisions

Short ADR-style log. Newest last.

### D1 – Modular monolith with a separate worker process (2026-12-11)
Flask API and APScheduler worker share code but run as separate processes. Collection never runs inside a web
request, and multiple web workers cannot start duplicate runs. Manual syncs are queued rows the worker executes.

### D2 – Mutual exclusion via PostgreSQL advisory lock (2026-12-11)
`pg_try_advisory_lock` on a dedicated connection. It is released automatically if the process dies, so a crash
never blocks future runs. Stale `running` rows are marked failed when the worker starts.

### D3 – SQLite for automated tests, PostgreSQL everywhere else (2026-12-11)
Models stay portable (JSON→JSONB variant, VARCHAR+CHECK enums, UTC TypeDecorator). Tests need no database server.
PostgreSQL-specific behaviour (advisory lock) has a SQLite fallback and needs manual verification on PostgreSQL.

### D4 – flask-openapi3 for validation and OpenAPI (2026-12-11)
Pydantic v2 models drive both request validation and the OpenAPI document (`/api/docs`). The validation callback
is customised to the project's error envelope and never echoes input.

### D5 – Session cookie + CSRF token instead of JWT (2026-12-11)
Single user, same-origin (Vite proxy). HttpOnly cookies avoid storing tokens in JS; a per-session CSRF token
protects unsafe methods.

### D6 – Job sources (2026-12-11)
- Arbeitnow: enabled. Terms require a link back (shown in the UI); access may be revoked; personal use.
- Greenhouse: enabled with 11 board tokens verified on 2026-12-11 (celonis, n26, contentful, sumup, hellofresh,
  raisin, trivago, helsing, commercetools, staffbase, solarisbank). `traderepublic` responded but is a
  "Customer Council" sub-board, so it is excluded. Recruiter `metadata` is discarded.
- Bundesagentur für Arbeit: **not implemented**. The API is only documented by the community (bundesAPI); the BA
  states it offers no official API. Open issues report 403s, a detail endpoint returning 404 (no descriptions) and
  schema changes (v4 → v6). Terms of use are unknown. Revisit after a manual test with
  `X-API-Key: jobboerse-jobsuche` against `/pc/v6/jobs`.

### D7 – Unknown stays unknown (2026-12-11)
Work mode is only classified from explicit signals (`remote: false` is not "on-site"). Missing salary, dates and
locations are `null`. Jobs with unknown country are kept by default (configurable) except for Greenhouse, whose
boards are global.

### D8 – Duplicates are flagged, not merged (2026-12-11)
Cross-source duplicates require same normalised company, same city and identical/near-identical title (≥ 95).
They get `duplicate_of_id` and are hidden by default, so wrong matches are reversible.

### D9 – Phase 2 model choices (decided 2026-12-11, not yet implemented)
- Embeddings: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (Apache-2.0) instead of
  `all-MiniLM-L6-v2`, because many listings are German. Configurable.
- LLM: `qwen3:4b` via Ollama (Apache-2.0). Configurable. Scores are computed deterministically in Python; the LLM
  only extracts structured requirements and writes explanations.
- PDF parsing: PyMuPDF (AGPL-3.0). Acceptable for a local personal tool; if JobPilot is ever offered as a network
  service, switch to `pypdf` (BSD) or comply with AGPL.
- Candidate profile seed: where the original spec and the CV disagree, the CV wins (title "Full Stack Software
  Engineer", graduation March 2027). Spec-only items are not seeded.

### D10 – Frontend library versions (2026-12-11)
Installed latest majors: React 19.3, Vite 8, TypeScript 7, Tailwind 4, Zod 4, Vitest 5, TanStack Router 1 (code-based
routes, no code generation). UI primitives are hand-written in shadcn style (no Radix yet); add Radix when dialogs
and menus are needed.

### D11 – Personal profile data stays out of git (2026-12-12)
The repository has a GitHub remote. The profile seed built from the CV lives in `data/profile_seed.json`
(git-ignored) and is loaded with `flask profile import`. Only a synthetic example is committed
(`docs/profile_seed.example.json`, also the test fixture). Facts come from the CV only; unknown values (e.g.
employment type of each role, skill levels, salary expectation) are left empty for the user to fill in.

### D12 – Matching: deterministic scores, unknown is not negative (2026-12-12)
Scores are computed in Python from components with explicit statuses. Missing information is excluded and
reported (`coverage`), but low coverage pulls the score halfway towards 50 and blocks "strong", so postings that
say nothing do not outrank well-described matches. Hard caps make must-have gaps visible (59), language below B1
on a posting in that language (74), and exclusions (39). Calibration constants (semantic 0.25→0, 0.65→1) are
first guesses; tune after a live run.

### D13 – Embeddings optional and worker-only (2026-12-12)
`sentence-transformers` pulls in PyTorch, so it is in `requirements-ml.txt`; only the scheduler image installs it
(CPU wheels). The web process never loads the model. Job texts are chunked (the model reads ~128 tokens).
Default model unchanged from D9 (multilingual, ~470 MB download on first use).

### D14 – LLM on demand, grounded (2026-12-12)
Ollama is called per job from the UI/CLI, not in batch, because a 4B model on CPU takes 10–60 s per call. Output
must match a JSON schema, and each value must be supported by the job text; otherwise the rule-based value stays.
Only local Ollama hosts are allowed by default because prompts include profile facts. `think: false` and
`temperature: 0` for reproducibility. The API's gunicorn timeout was raised to 200 s for these requests.

### D15 – CV storage (2026-12-12)
PDF only, verified by magic bytes, 10 MB / 15 pages, random file names under `DATA_DIR`, mode 600, download as
attachment with `no-store`. The 1 MB request limit stays for JSON; only the upload endpoint gets a higher limit.

### D16 – Application documents: rules first, AI optional and fact-checked (2026-12-12)
Drafts are assembled from profile facts by rules, so they are correct without Ollama. The LLM only rewords prose
from a curated facts object (never the raw posting) and every sentence passes a strict fact check (technologies,
numbers, language levels, links). A removed sentence costs fluency; an invented claim costs credibility. Unknown
facts are `[placeholders]` that block approval, instead of plausible-sounding guesses.

### D17 – Immutable document versions (2026-12-12)
`application_documents` rows are inserted, never updated in content; unique `(job_id, doc_type, version)`.
Editing saves a new version with `parent_id`. Only metadata changes in place: `approved_at` and the cached export
file names. Old versions are not deleted from the UI or API.

### D18 – Export libraries (2026-12-12)
DOCX with python-docx (MIT). PDF with PyMuPDF's `Story` (HTML subset → PDF), already a dependency, so no
WeasyPrint/system libraries are needed. Text is HTML-escaped before rendering. Fonts are the PDF base fonts with
MuPDF's Unicode fallback (umlauts, dashes and German quotes verified in tests).

### D19 – Contact details in the profile (2026-12-12)
CVs and letters need an e-mail address, so the profile gained `email`, `phone` and `links`. They stay in the local
database, are never logged, and are excluded from the matching signature. The git-ignored seed does not contain them;
the user adds them in the UI.

### D20 – DOCX CV upload (2026-12-12)
Accepted when the file is a zip containing `word/document.xml`; entry count and unpacked size are checked before
python-docx parses it (zip bomb protection). Page count is `NULL` for DOCX.

### D21 – Applications keep a snapshot of the job (2026-12-12)
Title, company, URL, description and match score are copied when you start tracking, so an application stays
complete when the posting disappears or is re-scored. The match score is refreshed once more when the status
becomes *applied* ("score at application time"). One application per job (unique `job_id`); a second attempt
returns `409` with the existing id.

### D22 – Kanban without a drag-and-drop library (2026-12-12)
Native HTML5 drag and drop on desktop, and a status menu on every card for keyboard users and tablets (HTML5 DnD
does not work with touch). Moves are optimistic and rolled back on error. No new dependency.

### D23 – Derived, idempotent reminders (2026-12-12)
Automatic reminders are recomputed from the application state instead of being scheduled by the worker, keyed by
`auto_key` so they are never duplicated and move when settings change. In-app only for now (the spec forbids
automatic e-mails). Time zone and hour are settings; `tzdata` is a dependency.

### D24 – Foreign keys enforced in SQLite tests (2026-12-12)
Tests now enable `PRAGMA foreign_keys` so `ON DELETE` rules behave as in PostgreSQL. Not enabled for the app
itself: SQLite is only a test database, and Alembic's batch migrations on SQLite need it off.

### D25 – Hand-written charts, validated palette (2026-12-12)
The six dashboard charts are small HTML/CSS components (`frontend/src/components/charts`: bar list, columns, meters,
card with table view) instead of a chart library: the forms are simple, it adds no dependency or bundle weight, and
the tokens stay ours. One data hue (`--chart-1`) plus a gray for de-emphasised data (`--chart-muted`), checked with a
palette validator for light and dark against the panel colour. The gray is low-contrast on purpose, so every value
is also printed as text and every chart has a table view. Status colours are not used for data.

### D26 – Statistics, rule-based suggestions and AI text are kept apart (2026-12-12)
The spec asks to separate facts from AI suggestions. Statistics are counted in SQL/Python and shown as numbers.
Suggestions come from fixed, tested rules with minimum sample sizes (≥ 3 jobs or submissions) and always show the
numbers they are based on; they never claim a skill you lack. The AI summary is optional, on demand and not
stored; the model receives only aggregate numbers and skill names (no job descriptions, no CV), and its sentences
pass the Phase 3 fact check against those numbers. Each kind has its own label in the UI.

### D27 – Job categories from titles (2026-12-12)
"Applications by job category" uses a keyword classifier on the job title (full-stack, frontend, backend, mobile,
data & AI, DevOps & cloud, QA, software engineering, other; first match wins). It is cheap, predictable and works
for manually entered applications without a job record. No schema change.

### D28 – Phase 6 is built item by item (2026-12-12)
Phase 6 in the spec is a list of optional additions and asks not to start before the earlier phases are stable.
Interview preparation was chosen first. Held back: e-mail integration (needs mailbox credentials and an approved
provider, and must never send by itself), salary benchmarking (no official free data source, so it would risk
invented figures) and the Bundesagentur (no official API). German cover letters exist since Phase 3.

### D29 – Interview preparation: rules first, AI optional (2026-12-12)
Questions come from fixed rules over the job's requirements (the same analysis as matching; for manual
applications the stored description) and talking points only from profile highlights, so it works without a model
and invents nothing. Skills you lack become "gap" questions with honest advice; related skills are named. The
optional AI step writes practice answers for introduction, motivation and experience questions from the Studio's
curated facts (never the raw description) and passes the same fact check. One preparation per application
(`interview_preps`), rebuilt in place; your notes are stored separately by question key and survive rebuilds.
English only for now.

