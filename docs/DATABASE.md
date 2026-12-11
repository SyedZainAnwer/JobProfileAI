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

## Planned tables

| Phase | Tables |
|---|---|
| 2 | `candidate_profiles`, `experiences`, `education`, `skills`, `projects`, `languages`, `profile_preferences`, `job_requirements`, `job_embeddings`, `job_matches` (unique job + profile version), `saved_jobs` |
| 3 | `documents` (unique job + type + version; never overwritten) |
| 4 | `applications`, `application_events`, `reminders` |
