// Types mirroring backend/app/schemas. Keep in sync with docs/API.md.

export type WorkMode = "remote" | "hybrid" | "onsite" | "unknown";
export type EmploymentType =
  | "full_time"
  | "part_time"
  | "internship"
  | "working_student"
  | "contract"
  | "apprenticeship"
  | "unknown";
export type Seniority =
  "intern" | "junior" | "mid" | "senior" | "lead" | "unknown";
export type RunStatus = "queued" | "running" | "success" | "partial" | "failed";
export type RunTrigger = "manual" | "scheduled" | "cli";

export interface Envelope<T> {
  data: T;
  meta?: Record<string, unknown>;
}

export interface PageMeta {
  page: number;
  page_size: number;
  total: number;
  total_pages: number;
}

export interface SourceRef {
  key: string;
  name: string;
}

export interface Salary {
  min: string | null;
  max: string | null;
  currency: string | null;
  period: string | null;
}

export interface JobSummary {
  id: number;
  title: string;
  company_name: string;
  location_raw: string | null;
  city: string | null;
  country: string | null;
  work_mode: WorkMode;
  employment_type: EmploymentType;
  seniority: Seniority;
  description_language: "en" | "de" | null;
  salary: Salary | null;
  published_at: string | null;
  first_seen_at: string;
  is_active: boolean;
  duplicate_of_id: number | null;
  application_url: string | null;
  source: SourceRef;
}

export interface JobDetail extends JobSummary {
  region: string | null;
  company_website: string | null;
  description_text: string | null;
  tags: string[];
  source_updated_at: string | null;
  last_seen_at: string;
  external_id: string;
}

export interface FacetValue {
  value: string;
  label?: string;
  count: number;
}

export interface JobFacets {
  cities: FacetValue[];
  companies: FacetValue[];
  sources: FacetValue[];
}

export interface Counters {
  fetched: number;
  created: number;
  updated: number;
  unchanged: number;
  duplicates: number;
  filtered_out: number;
  invalid: number;
  failed_requests: number;
  deactivated: number;
}

export interface RunSourceResult extends Counters {
  status: RunStatus;
  error_message: string | null;
  started_at: string | null;
  finished_at: string | null;
  source: SourceRef;
}

export interface CollectionRun extends Counters {
  id: number;
  trigger: RunTrigger;
  status: RunStatus;
  requested_sources: string | null;
  error_message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  source_results: RunSourceResult[];
}

export interface SyncStatus {
  active_run: CollectionRun | null;
  latest_run: CollectionRun | null;
  last_successful_run: CollectionRun | null;
  worker: { online: boolean; last_heartbeat_at: string | null };
  /** When the next automatic run starts (in the past = due now); null when auto-sync is off. */
  next_scheduled_sync_at: string | null;
}

export interface JobSource {
  key: string;
  name: string;
  enabled: boolean;
  config: Record<string, unknown>;
  last_success_at: string | null;
  supported: boolean;
}

export interface CollectionSettings {
  auto_sync_enabled: boolean;
  interval_hours: number;
  target_keywords: string[];
  exclude_keywords: string[];
  countries: string[];
  include_unknown_country: boolean;
  inactive_after_days: number;
}

export interface SessionInfo {
  user: { id: number; email: string };
  csrf_token: string;
}
