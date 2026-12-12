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

## Phase 3 – Application Studio 🟡

| Task | Status |
|---|---|
| Master CV upload as PDF or DOCX, original kept unchanged, text extraction, skill/language suggestions | ✅ |
| CV templates: Frontend Developer, Full-Stack Developer, Software Engineer (suggested from the job title) | ✅ |
| Tailored CV: matching skills first, relevant bullets and projects, job terminology, no padding, missing skills reported | ✅ |
| Cover letters (EN/DE) from profile facts; unknown facts become `[placeholders]` | ✅ |
| Application answers: why this position, why this company, relevant experience, salary expectation, start date | ✅ |
| Optional Ollama wording, every sentence fact-checked against the profile | 🟡 tested with mocked responses; needs a run against a real model |
| Editing in the browser, saved as new versions | ✅ |
| DOCX (python-docx) and PDF (PyMuPDF) export, rendered once per version | ✅ |
| Immutable versions (unique job + type + version), human approval, nothing sent automatically | ✅ |
| Contact details (e-mail, phone, links) in the profile for document headers | ✅ |
| Backend tests (218) / frontend tests (50) | ✅ |
| **Acceptance: select a job and generate an editable, factually accurate application** | 🟡 needs `flask db upgrade` and a review of the drafts with the real profile |

Not done: structured extraction of a CV into profile fields (the profile is still entered or imported as JSON;
uploads give suggestions only), and translation of profile texts for German CVs.

## Phase 4 – Application tracking 🟡

| Task | Status |
|---|---|
| Applications from a job (snapshot of title, company, URL, description, match score) or entered by hand | ✅ |
| Kanban board with the 9 statuses; drag and drop, plus a status menu on each card for keyboard and tablet | ✅ |
| Detail page: dates, recruiter, interview, salary offered, notes, linked CV and cover letter versions | ✅ |
| Timeline: automatic events (status changes, documents generated/linked, interview scheduled) and your own | ✅ |
| Reminders: follow-up and "no answer yet" after applying, interview, your follow-up date, custom; in-app only | ✅ |
| Configurable intervals, time of day and time zone (Settings → Reminders); due count in the menu and dashboard | ✅ |
| Backend tests (231) / frontend tests (64) | ✅ |
| **Acceptance: I can manage all my job applications in one place** | 🟡 needs `flask db upgrade` and use with real applications |

## Phase 5 – Dashboard and analytics 🟡

| Task | Status |
|---|---|
| Job discovery statistics: active, new this week, matching your profile (good/strong), saved, awaiting review | ✅ |
| Application statistics for 30 days / 90 days / 12 months / all time: total, submitted, interviews, offers, rejections, response rate | ✅ |
| Charts: applications over time, conversion (response/interview/offer), status distribution, by job category, jobs by location, most requested technologies; each with a table view | ✅ |
| Suggestions derived by fixed rules, each showing the numbers it is based on ("Derived from your data") | ✅ |
| Optional AI summary from the aggregate numbers only, fact-checked, labelled "AI-generated", not stored | ✅ |
| Backend tests (258) / frontend tests (73) | ✅ |
| **Acceptance: I can understand the progress and effectiveness of my job search** | 🟡 needs use with real jobs and applications |

## Phase 6 – Improvements 🟡

The spec lists optional additions; they are built one at a time (D28).

| Task | Status |
|---|---|
| Interview preparation per application: likely questions from the job's skills and tasks, talking points from your profile, gaps, questions to ask, your notes | ✅ |
| Optional AI practice answers (local model, fact-checked, labelled) | ✅ |
| Backend tests (267) / frontend tests (75) | ✅ |
| German cover letters | ✅ since Phase 3 |
| Lever job source | ⬜ |
| Export and backup from the app | ⬜ |
| Company research from your own data (no scraping) | ⬜ |
| E-mail integration | ⏸ needs mailbox credentials and an approved provider; never sends automatically |
| Salary benchmarking | ⏸ no official free data source; would risk invented numbers |
| Bundesagentur für Arbeit | ⏸ no official API (D6) |
