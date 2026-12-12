# API

Base path `/api/v1`. Live OpenAPI: `http://localhost:5001/api/docs` (JSON at `/api/docs/openapi.json`).

## Conventions

- Success: `{"data": <payload>, "meta": {...}}` (`meta` only where useful, e.g. pagination).
- Error: `{"error": {"code": "not_found", "message": "Job not found.", "details": [...]}}`.
- Validation errors: `422`, `code = "validation_error"`, `details = [{loc, msg, type}]` (input values are never echoed).
- Authentication: session cookie from `POST /auth/login`. Unsafe methods need header `X-CSRF-Token`.
- `401 unauthorized`, `403 csrf_failed`, `404 not_found`, `429 too_many_attempts`, `500 internal_error`.
- Timestamps are ISO-8601 UTC. Unknown values are `null` (or `"unknown"` for enums).

## Endpoints (Phase 1)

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

## Planned (later phases)

`POST /jobs/{id}/analyze`, `GET /matches`, `GET|PUT /profile`, `/applications`, `/documents/generate`,
`GET /documents`, `GET /dashboard/stats`.
