# API

Base path `/api/v1`. Live OpenAPI: `http://localhost:5001/api/docs` (JSON at `/api/docs/openapi.json`).

## Conventions

- Success: `{"data": <payload>, "meta": {...}}` (`meta` only where useful, e.g. pagination).
- Error: `{"error": {"code": "not_found", "message": "Job not found.", "details": [...]}}`.
- Validation errors: `422`, `code = "validation_error"`, `details = [{loc, msg, type}]` (input values are never echoed).
- Authentication: session cookie from `POST /auth/login`. Unsafe methods need header `X-CSRF-Token`.
- `401 unauthorized`, `403 csrf_failed`, `404 not_found`, `429 too_many_attempts`, `500 internal_error`.
- Timestamps are ISO-8601 UTC. Unknown values are `null` (or `"unknown"` for enums).

## Endpoints

| Method | Path | Description |
|---|---|---|
| GET | `/health` | Public. `{status, database}`; `503` when the database is unreachable |
| POST | `/auth/login` | `{email, password}` → `{user, csrf_token}`; `401 invalid_credentials`, `429 too_many_attempts` |
| POST | `/auth/logout` | Ends the session |
| GET | `/auth/me` | Current session `{user, csrf_token}` |
| GET | `/jobs` | List jobs (see query below); `meta = {page, page_size, total, total_pages}` |
| GET | `/jobs/facets` | `{cities, companies, sources}` value counts for filters |
| GET | `/jobs/{id}` | Job detail incl. `description_text`, `tags`; `404` if missing |
| POST | `/jobs/sync` | Body `{sources?: string[]}`. Queues a run → `202`, `meta.created=false` if one was already active; `422 unknown_source` |
| GET | `/sync/status` | `{active_run, latest_run, last_successful_run, worker: {online, last_heartbeat_at}, next_scheduled_sync_at}` (null = auto-sync off) |
| GET | `/sync/runs?limit=20` | Recent runs with per-source results |
| GET | `/settings/collection` | Collection settings |
| PUT | `/settings/collection` | Replace collection settings (validated) |
| GET | `/sources` | Job sources with config and `supported` flag |
| PATCH | `/sources/{key}` | `{enabled?, config?}`; config validated by the source's collector |

### `GET /jobs` query parameters

| Param | Values |
|---|---|
| `q` | free text in title, company, description (≤ 200 chars) |
| `city` | city name; aliases match (`Munich` = `München`) |
| `company` | company name (normalised comparison) |
| `source` | `arbeitnow`, `greenhouse` |
| `work_mode` | `remote`, `hybrid`, `onsite`, `unknown` |
| `employment_type` | `full_time`, `part_time`, `internship`, `working_student`, `contract`, `apprenticeship`, `unknown` |
| `seniority` | `intern`, `junior`, `mid`, `senior`, `lead`, `unknown` |
| `language` | `en`, `de` (language of the listing text) |
| `include_inactive`, `include_duplicates` | `true` / `false` (default `false`) |
| `sort` | `published_at` (default), `first_seen_at`, `title`, `company` |
| `order` | `asc`, `desc` (default `desc`; nulls always last) |
| `page`, `page_size` | `page ≥ 1`, `1 ≤ page_size ≤ 100` (default 20) |

### Collection run object

```json
{
  "id": 3, "trigger": "manual", "status": "partial",
  "fetched": 230, "created": 41, "updated": 5, "unchanged": 120, "duplicates": 2,
  "filtered_out": 60, "invalid": 1, "failed_requests": 1, "deactivated": 0,
  "error_message": null, "created_at": "…", "started_at": "…", "finished_at": "…",
  "source_results": [
    {"source": {"key": "greenhouse", "name": "Greenhouse job boards"}, "status": "partial",
     "error_message": "brokenco: HTTP 404", "...counters": 0}
  ]
}
```

### Profile and matching (Phase 2)

| Method | Path | Notes |
|---|---|---|
| GET | `/profile` | The candidate profile, or `null` |
| PUT | `/profile` | Replace the whole profile (validated; lists are rebuilt in the given order) |
| GET / POST | `/profile/cv` | List CVs / upload a PDF or DOCX (`multipart/form-data`, field `file`); returns extracted text and suggestions |
| GET / DELETE | `/profile/cv/{id}` | CV with extracted text / delete it (file and row) |
| GET | `/profile/cv/{id}/file` | Download the original file (attachment, `no-store`) |
| GET | `/jobs/{id}/match` | Full breakdown; scores the job on demand. `404 no_profile` without profile |
| POST | `/jobs/{id}/analyze` | `{requirements, explanation}` via Ollama. `503 llm_unavailable`, `502 llm_invalid_output` |
| PATCH | `/jobs/{id}/match` | `{recommendation: strong\|good\|possible\|low\|null, note}` – your override |
| PUT / DELETE | `/jobs/{id}/saved` | Save (`{note}`) / unsave |
| GET / PUT | `/settings/matching` | `{weights: {technical, experience, education, location_language, salary_employment}}`, sum 100 |
| GET | `/matching/status` | `{profile_exists, total_jobs, scored_jobs, pending_jobs, embeddings}` |
| GET | `/ai/status` | Availability of the embedding model and Ollama |

`GET /jobs` additionally accepts `sort=score|salary`, `min_score`, `recommendation`, `skill`, `graduate_friendly`,
`saved`; each job carries `match` (`score`, `recommendation`, `effective_recommendation`, `overridden`, `coverage`,
`up_to_date`), `saved` and `skills`. The spec's `GET /matches` is covered by `GET /jobs?sort=score`.

### Application Studio (Phase 3)

| Method | Path | Notes |
|---|---|---|
| POST | `/documents/generate` | `{job_id, type: cv\|cover_letter\|answers, language: en\|de, template?, use_ai}` → `201` new version. `409 no_profile`, `503 llm_unavailable`, `502 llm_invalid_output` |
| GET | `/documents` | Versions, newest first; filters `job_id`, `type`. Summaries without content |
| GET | `/documents/{id}` | One version: `content`, `warnings`, open `placeholders`, `exported` formats, `profile_changed` |
| POST | `/documents/{id}/versions` | `{content}` → `201` new version with `parent_id`; the edited version is unchanged. `409 no_changes`, `422 invalid_content` |
| PUT | `/documents/{id}/approval` | `{approved}` – your review mark. `409 placeholders_left` while `[...]` remain. Sends nothing |
| GET | `/documents/{id}/export?format=pdf\|docx` | File download (attachment, `no-store`); rendered once per version |
| GET | `/documents/templates` | CV templates (`key`, `label`, `description`) |

`content` is plain text in a fixed structure (`kind` = `cv`: header + sections with text, skill groups and entries;
`cover_letter`: sender, recipient, date, subject, salutation, paragraphs, closing, signature; `answers`: list of
`{key, question, answer}`). See `backend/app/studio/content.py`.

### Applications and reminders (Phase 4)

| Method | Path | Notes |
|---|---|---|
| GET | `/applications` | All applications in board order; filters `status`, `q` (company/title). Each has `next_reminder`, `overdue_reminders` |
| POST | `/applications` | `{job_id}` or `{company, job_title, job_url?, description?}`, optional `status`, `notes`. `409 already_tracked` with `details.application_id` |
| GET | `/applications/{id}` | Detail with `events` (newest first), `reminders`, linked `cv_document` / `cover_letter_document`, `job_active` |
| PATCH | `/applications/{id}` | Partial update; `null` clears a field. Status changes and document links go on the timeline. `422 invalid_document` |
| POST | `/applications/{id}/move` | `{status, position}` – Kanban drag and drop |
| DELETE | `/applications/{id}` | Deletes timeline and reminders too; generated documents are kept |
| POST | `/applications/{id}/events` | `{event_type, note?, occurred_at?}` for manual types (note, recruiter_contacted, interview_completed, followed_up, …); no future dates |
| POST | `/applications/{id}/reminders` | `{title, due_at}` (timestamp with offset) |
| GET | `/reminders` | `state=open\|done\|all`; `meta.overdue` = open reminders already due |
| PATCH / DELETE | `/reminders/{id}` | `{done?, due_at?, title?}` / delete (only your own; automatic ones are marked done) |
| GET / PUT | `/settings/reminders` | `{follow_up_days, review_after_days, interview_hours_before, hour_of_day, timezone}`; saving moves open automatic reminders |

`GET /jobs/{id}` includes `application: {id, status}` when the job is tracked.

### Interview preparation (Phase 6)

| Method | Path | Notes |
|---|---|---|
| GET | `/applications/{id}/interview-prep` | The preparation or `null` |
| POST | `/applications/{id}/interview-prep` | `{use_ai?}` – build or rebuild; notes are kept for questions that still exist. `409 no_profile`, `503 llm_unavailable`, `502 llm_invalid_output` |
| PATCH | `/applications/{id}/interview-prep/notes` | `{notes: {key: text}}` merged; empty text removes a note; key `general` for free notes. `404` before the first build, `422 unknown_question` |

Each question: `key` (stable, e.g. `exp:React`, `gap:GraphQL`, `task:0`), `category` (introduction, motivation,
experience, role, technical, gap, behavioural), `question`, `reason`, `talking_points`, `sample_answer` (AI only).
Response also has `gaps`, `questions_to_ask`, `warnings`, `method`, `model`, `profile_changed`.

### Dashboard (Phase 5)

| Method | Path | Notes |
|---|---|---|
| GET | `/dashboard/stats` | `range=30d\|90d\|365d\|all` (default `90d`). `jobs` (current state), `applications` (in range), `charts`, `observations` |
| POST | `/dashboard/insights/ai` | `{range}` → `{summary, removed, model, generated_at}`. Not stored. `503 llm_unavailable`, `502 llm_invalid_output` |

`jobs`: `active`, `new_this_week`, `scored`, `good_matches`, `strong_matches`, `saved`, `awaiting_review` (good or
strong, neither saved nor tracked), `graduate_friendly`. Active means active and not a duplicate.

`applications`: an application is in the range when it was submitted (`applied_on`), or created if never submitted.
`submitted` = applied or any later status (rejected only if it was applied before); `responses` = submitted and reached
screening, an interview, an offer or a rejection; `interviews` = reached an interview status or has an interview
event. Rates are shares of `submitted` (`null` when nothing was submitted).

`charts`: `applications_over_time` (`interval` week ≤ 120 days, else month; empty periods included),
`status_distribution` (all 9 statuses), `funnel`, `applications_by_category` (category from the job title),
`jobs_by_location` (top 8 + Other), `top_technologies` (top 12 skills by active jobs, with `status`
have/related/missing against your profile).

`observations`: `{id, text, basis, action?}` computed by fixed rules (`backend/app/analytics/insights.py`); `basis`
names the numbers each one uses.
