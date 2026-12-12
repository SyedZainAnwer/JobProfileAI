# Database

PostgreSQL 16 in development and production; SQLite in-memory only for automated tests. Migrations live in
`backend/migrations` (Alembic via Flask-Migrate). Constraint names follow the naming convention in
`app/extensions.py`.

All tables have `id` (serial PK), `created_at`, `updated_at` (timestamptz, UTC).

## Phase 1 tables

### `users`
| Column | Type | Notes |
|---|---|---|
| email | varchar(255) | unique, stored lower-case |
| password_hash | varchar(255) | Werkzeug scrypt |

### `app_settings`
| Column | Type | Notes |
|---|---|---|
| key | varchar(100) | unique: `collection`, `scheduler_heartbeat` |
| value | jsonb | validated by Pydantic (`CollectionSettings`) |

### `job_sources`
| Column | Type | Notes |
|---|---|---|
| key | varchar(50) | unique: `arbeitnow`, `greenhouse` |
| name | varchar(100) | |
| enabled | boolean | |
| config | jsonb | e.g. `{"max_pages": 10}`, `{"boards": ["celonis", …]}` validated per collector |
| last_success_at | timestamptz | null until the first successful run |

### `jobs`
| Column | Type | Notes |
|---|---|---|
| source_id | FK → job_sources | |
| external_id | varchar(255) | **unique (source_id, external_id)**; Greenhouse: `board:id` |
| title, title_normalized | varchar(500) | normalised: lower-case, accents folded, gender markers removed |
| company_name, company_normalized | varchar(255) | normalised: legal forms removed; indexed |
| company_website | varchar(1000) | nullable |
| location_raw | varchar(500) | as provided |
| city / region / country | varchar | parsed; country ISO-3166 alpha-2; nullable; city indexed |
| work_mode | varchar(32) + CHECK | remote, hybrid, onsite, unknown |
| employment_type | varchar(32) + CHECK | full_time, part_time, internship, working_student, contract, apprenticeship, unknown |
| seniority | varchar(32) + CHECK | intern, junior, mid, senior, lead, unknown |
| description_html | text | kept for re-processing, never rendered |
| description_text | text | plain text shown in the UI |
| description_language | varchar(8) | en, de or null |
| tags | jsonb | source tags / departments |
| salary_min, salary_max | numeric(12,2) | null when not provided |
| salary_currency, salary_period | varchar | null when not provided |
| application_url | varchar(2000) | http(s) only |
| published_at | timestamptz | null when unknown |
| source_updated_at | timestamptz | provider's update time |
| first_seen_at, last_seen_at | timestamptz | indexed (`first_seen_at`) |
| is_active | boolean | false after `inactive_after_days` without being seen |
| fingerprint | varchar(64) | sha256(company_norm, title_norm, city); indexed |
| content_hash | varchar(64) | detects changed listings |
| duplicate_of_id | FK → jobs, ON DELETE SET NULL | set for detected duplicates |
| raw_payload | jsonb | allow-listed source fields, personal data removed |

Indexes: `(is_active, published_at)`, `company_normalized`, `city`, `fingerprint`, `first_seen_at`.

### `collection_runs`
| Column | Type | Notes |
|---|---|---|
| trigger | varchar + CHECK | manual, scheduled, cli |
| status | varchar + CHECK | queued, running, success, partial, failed (indexed) |
| requested_sources | varchar(255) | comma-separated keys or null (= all enabled) |
| started_at, finished_at | timestamptz | |
| error_message | varchar(500) | |
| counters | int | fetched, created, updated, unchanged, duplicates, filtered_out, invalid, failed_requests, deactivated |

### `collection_run_sources`
Per-source result of a run: `run_id` (FK, cascade), `source_id`, `status`, timestamps, `error_message`, same counters.

## Phase 2 tables

- `candidate_profiles` – one per user (`user_id` unique). Basics plus matching preferences (target titles,
  preferred cities/countries, work modes, employment types, relocation, minimum salary, preferred/excluded
  technologies, excluded companies/keywords, work authorisation). Lists are JSON(B).
- `profile_skills` (unique profile + name; optional level), `profile_experiences` (dates, `is_current`,
  `employment_type` – student/part-time count half towards years of experience, `highlights`, `technologies`),
  `profile_education` (`degree_level`, `status`; `end_date` is the expected date while in progress),
  `profile_projects`, `profile_languages` (unique profile + language; CEFR level, `fluent`, `native`).
  Child rows carry `position` for ordering and are replaced as a whole on `PUT /profile`.
- `cv_documents` – uploaded CVs (PDF or DOCX): display name, random `stored_name`, content type, size, SHA-256,
  page count (`NULL` for DOCX), extracted text, `is_master`.
- `job_analyses` – one per job: extracted `requirements` (JSON), `method` (`rules`/`llm`), `version`, `model`,
  the job `content_hash` it was made from.
- `job_skills` – canonical skills per job (`required` flag), denormalised from the analysis for filtering/facets.
- `job_matches` – one per job: `overall_score`, `coverage`, `recommendation`, `breakdown` (JSON with categories,
  skills, concerns, caps, summary), `semantic_similarity`, `inputs_hash`, `profile_signature`, `job_content_hash`;
  `ai_explanation` (+ the inputs hash it was made for); the user's `recommendation_override` and `override_note`.
- `saved_jobs` – one per job, optional note.

## Phase 3 tables

- `application_documents` – tailored CVs, cover letters and answers. Unique `job_id` + `doc_type` + `version`;
  rows are never updated in content (generate again or save an edit = new row, `parent_id` points to the edited
  version). Columns: `language` (`en`/`de`), `template`, `source` (`generated`/`edited`), `method` (`rules`/`llm`),
  `model`, `content` (JSON, see API.md), `warnings`, `files` (exported file names under `DATA_DIR/documents/`),
  `profile_signature` (profile state it was built from), `created_at`, `approved_at` (your review mark).
- `candidate_profiles` gained `email`, `phone` and `links` (used only in document headers; not part of the matching
  signature, so editing them does not rescore jobs).

## Phase 4 tables

- `applications` – one per job (`job_id` unique, `SET NULL` if the job row is deleted) or entered by hand
  (`job_id` NULL). Snapshot: `company`, `job_title`, `job_url`, `description_snapshot`, `match_score` (at tracking,
  refreshed when the status becomes *applied*). `status` (9 values) + `position` (order in the Kanban column,
  index on both), `applied_on`, `follow_up_on`, `cv_document_id` / `cover_letter_document_id` (→
  `application_documents`, `SET NULL`), recruiter name/e-mail/phone, `next_interview_at`, `interview_notes`,
  `salary_offered` + currency, `notes`, timestamps.
- `application_events` – append-only timeline: `event_type`, `occurred_at`, `from_status`/`to_status`, `note`,
  `automatic` (false = added by you).
- `reminders` – `kind` (follow_up, interview, review, custom), `title`, `due_at` (UTC), `done_at`, `auto_key`
  (unique per application; identifies automatic reminders so they are created once and moved, not duplicated).

Phase 5 added no tables: dashboard statistics are computed on request from the existing tables.

## Phase 6 tables

- `interview_preps` – one per application (`application_id` unique, `CASCADE`). `content` (JSON: questions with
  category, reason, talking points and an optional AI practice answer; skill gaps; questions to ask), `notes`
  (JSON, question key → your text; `general` for free notes; kept when rebuilt), `warnings` (sentences removed by
  the fact check), `method` (rules/llm), `model`, `profile_signature`, `generated_at`, timestamps.
