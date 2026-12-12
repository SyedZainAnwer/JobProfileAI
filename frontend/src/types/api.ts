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
export type Recommendation = "strong" | "good" | "possible" | "low";
export type MatchStatus = "confirmed" | "partial" | "missing" | "mismatch";
export type SkillLevel = "beginner" | "intermediate" | "advanced" | "expert";
export type LanguageLevel = "a1" | "a2" | "b1" | "b2" | "c1" | "fluent" | "c2" | "native";
export type DegreeLevel = "vocational" | "bachelor" | "master" | "phd" | "other";
export type EducationStatus = "in_progress" | "completed" | "discontinued" | "unknown";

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
  match: MatchSummary | null;
  saved: boolean;
  /** Skills found in the posting, required first. */
  skills: string[];
}

export interface MatchSummary {
  score: number;
  recommendation: Recommendation;
  effective_recommendation: Recommendation;
  overridden: boolean;
  coverage: number;
  up_to_date: boolean;
}

export interface JobDetail extends JobSummary {
  application?: { id: number; status: ApplicationStatus } | null;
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
  skills: FacetValue[];
  sources: FacetValue[];
}

export interface MatchComponent {
  key: string;
  label: string;
  status: MatchStatus;
  score: number | null;
  detail: string;
}

export interface MatchCategory {
  key: string;
  label: string;
  weight: number;
  score: number | null;
  status: MatchStatus;
  components: MatchComponent[];
}

export interface MatchingSkill {
  skill: string;
  via: string | null;
  required: boolean;
  credit: number;
}

export interface MatchBreakdown {
  version: string;
  summary: string;
  categories: MatchCategory[];
  matching_skills: MatchingSkill[];
  missing_skills: string[];
  missing_optional_skills: string[];
  concerns: string[];
  missing_information: string[];
  relevant_experience: string[];
  caps: string[];
  analysis_method: "rules" | "llm";
}

export interface JobRequirements {
  required_skills: string[];
  optional_skills: string[];
  min_years_experience: number | null;
  education: { level: DegreeLevel | null; field: string | null; required: boolean; alternative_accepted: boolean } | null;
  languages: { language: string; level: LanguageLevel | null; required: boolean; inferred: boolean }[];
  responsibilities: string[];
  graduate_friendly: boolean | null;
  graduate_signals: string[];
}

export interface AiExplanation {
  summary: string;
  reasons_to_apply: string[];
  reasons_to_hesitate: string[];
  suggested_next_step: string | null;
  model: string;
}

export interface MatchDetail {
  job_id: number;
  score: number;
  recommendation: Recommendation;
  effective_recommendation: Recommendation;
  coverage: number;
  computed_at: string;
  up_to_date: boolean;
  semantic_similarity: number | null;
  breakdown: MatchBreakdown;
  analysis: { method: "rules" | "llm"; model: string | null; analyzed_at: string; requirements: JobRequirements } | null;
  ai_explanation: AiExplanation | null;
  ai_explained_at: string | null;
  ai_explanation_outdated: boolean;
  override: { recommendation: Recommendation | null; note: string | null; at: string | null };
}

export interface ProfileSkill {
  name: string;
  category?: string | null;
  level?: SkillLevel | null;
  years?: string | number | null;
}

export interface ProfileExperience {
  company: string;
  title: string;
  location: string | null;
  employment_type: EmploymentType | null;
  start_date: string | null;
  end_date: string | null;
  is_current: boolean;
  highlights: string[];
  technologies: string[];
}

export interface ProfileEducation {
  institution: string;
  degree: string;
  degree_level: DegreeLevel | null;
  field_of_study: string | null;
  location: string | null;
  status: EducationStatus;
  start_date: string | null;
  end_date: string | null;
  grade: string | null;
  highlights: string[];
}

export interface ProfileProject {
  name: string;
  role: string | null;
  description: string | null;
  url: string | null;
  technologies: string[];
  highlights: string[];
}

export interface Profile {
  full_name: string | null;
  headline: string | null;
  summary: string | null;
  location: string | null;
  email: string | null;
  phone: string | null;
  links: string[];
  target_titles: string[];
  preferred_locations: string[];
  preferred_countries: string[];
  work_modes: Exclude<WorkMode, "unknown">[];
  employment_types: Exclude<EmploymentType, "unknown">[];
  willing_to_relocate: boolean | null;
  salary_min: string | number | null;
  salary_currency: string | null;
  preferred_technologies: string[];
  excluded_technologies: string[];
  excluded_companies: string[];
  excluded_keywords: string[];
  work_authorization: string | null;
  available_from: string | null;
  skills: ProfileSkill[];
  experiences: ProfileExperience[];
  education: ProfileEducation[];
  projects: ProfileProject[];
  languages: { language: string; level: LanguageLevel }[];
  updated_at?: string | null;
}

export interface CvDocument {
  id: number;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  page_count: number | null;
  is_master: boolean;
  uploaded_at: string;
}

export interface CvUpload {
  document: CvDocument & { extracted_text: string };
  suggestions: { skills: string[]; languages: string[] };
}

export interface ProviderStatus {
  enabled: boolean;
  available: boolean;
  model: string;
  detail: string | null;
}

export interface MatchingStatus {
  profile_exists: boolean;
  total_jobs: number;
  scored_jobs: number;
  pending_jobs: number;
  embeddings: ProviderStatus;
}

export interface AiStatus {
  embeddings: ProviderStatus;
  llm: ProviderStatus;
}

export interface MatchingWeights {
  technical: number;
  experience: number;
  education: number;
  location_language: number;
  salary_employment: number;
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

// --- Application Studio ---------------------------------------------------------------------------------------

export type DocumentType = "cv" | "cover_letter" | "answers";
export type DocumentLanguage = "en" | "de";

export interface SkillGroup {
  label: string;
  items: string[];
}

export interface CvEntry {
  title: string;
  subtitle: string | null;
  meta: string | null;
  bullets: string[];
  tags: string[];
}

export interface CvSection {
  kind: "summary" | "skills" | "experience" | "projects" | "education" | "languages" | "custom";
  heading: string;
  text: string | null;
  groups: SkillGroup[];
  entries: CvEntry[];
}

export interface CvContent {
  kind: "cv";
  header: { name: string; headline: string | null; contact: string[] };
  sections: CvSection[];
}

export interface LetterContent {
  kind: "cover_letter";
  sender: string[];
  recipient: string[];
  date: string | null;
  subject: string;
  salutation: string;
  paragraphs: string[];
  closing: string;
  signature: string;
}

export interface AnswersContent {
  kind: "answers";
  answers: { key: string; question: string; answer: string }[];
}

export type DocumentContent = CvContent | LetterContent | AnswersContent;

export interface DocumentSummary {
  id: number;
  job_id: number;
  doc_type: DocumentType;
  version: number;
  language: DocumentLanguage;
  template: string | null;
  source: "generated" | "edited";
  method: "rules" | "llm";
  model: string | null;
  parent_id: number | null;
  created_at: string;
  approved_at: string | null;
  job: { id: number; title: string; company_name: string };
}

export interface DocumentDetail extends DocumentSummary {
  content: DocumentContent;
  warnings: string[];
  placeholders: string[];
  exported: string[];
  profile_changed: boolean;
}

export interface CvTemplate {
  key: string;
  label: string;
  description: string;
}

export interface GenerateRequest {
  job_id: number;
  type: DocumentType;
  language: DocumentLanguage;
  template?: string | null;
  use_ai: boolean;
}

// --- Application tracker --------------------------------------------------------------------------------------

export type ApplicationStatus =
  | "interested"
  | "preparing"
  | "applied"
  | "recruiter_screening"
  | "technical_interview"
  | "final_interview"
  | "offer"
  | "rejected"
  | "withdrawn";

export type ApplicationEventType =
  | "job_saved"
  | "application_started"
  | "documents_generated"
  | "documents_linked"
  | "application_submitted"
  | "recruiter_contacted"
  | "interview_scheduled"
  | "interview_completed"
  | "offer_received"
  | "rejection_received"
  | "withdrawn"
  | "status_changed"
  | "followed_up"
  | "note";

export type ReminderKind = "follow_up" | "interview" | "review" | "custom";

export interface Reminder {
  id: number;
  application_id: number;
  kind: ReminderKind;
  title: string;
  due_at: string;
  automatic: boolean;
  done_at: string | null;
}

export interface ReminderWithApplication extends Reminder {
  application: { id: number; company: string; job_title: string; status: ApplicationStatus };
}

export interface ApplicationEvent {
  id: number;
  event_type: ApplicationEventType;
  occurred_at: string;
  from_status: ApplicationStatus | null;
  to_status: ApplicationStatus | null;
  note: string | null;
  automatic: boolean;
}

export interface ApplicationSummary {
  id: number;
  job_id: number | null;
  company: string;
  job_title: string;
  status: ApplicationStatus;
  position: number;
  match_score: number | null;
  applied_on: string | null;
  follow_up_on: string | null;
  next_interview_at: string | null;
  next_reminder: Reminder | null;
  overdue_reminders: number;
  updated_at: string;
}

export interface DocumentRef {
  id: number;
  doc_type: DocumentType;
  version: number;
  language: DocumentLanguage;
  approved_at: string | null;
}

export interface ApplicationDetail extends ApplicationSummary {
  job_url: string | null;
  description_snapshot: string | null;
  job_active: boolean | null;
  cv_document: DocumentRef | null;
  cover_letter_document: DocumentRef | null;
  recruiter_name: string | null;
  recruiter_email: string | null;
  recruiter_phone: string | null;
  interview_notes: string | null;
  salary_offered: string | number | null;
  salary_currency: string | null;
  notes: string | null;
  created_at: string;
  events: ApplicationEvent[];
  reminders: Reminder[];
}

export interface ApplicationCreate {
  job_id?: number;
  company?: string;
  job_title?: string;
  job_url?: string | null;
  description?: string | null;
  status?: ApplicationStatus;
  notes?: string | null;
}

export type ApplicationPatch = Partial<{
  status: ApplicationStatus;
  company: string;
  job_title: string;
  job_url: string | null;
  applied_on: string | null;
  follow_up_on: string | null;
  cv_document_id: number | null;
  cover_letter_document_id: number | null;
  recruiter_name: string | null;
  recruiter_email: string | null;
  recruiter_phone: string | null;
  next_interview_at: string | null;
  interview_notes: string | null;
  salary_offered: number | null;
  salary_currency: string | null;
  notes: string | null;
}>;

export interface ReminderSettings {
  follow_up_days: number;
  review_after_days: number;
  interview_hours_before: number;
  hour_of_day: number;
  timezone: string;
}

export type DashboardRange = "30d" | "90d" | "365d" | "all";

export interface JobStats {
  active: number;
  new_this_week: number;
  scored: number;
  good_matches: number;
  strong_matches: number;
  saved: number;
  awaiting_review: number;
  graduate_friendly: number;
}

export interface ApplicationStats {
  total: number;
  submitted: number;
  responses: number;
  interviews: number;
  offers: number;
  rejections: number;
  active: number;
  response_rate: number | null;
  interview_rate: number | null;
  offer_rate: number | null;
}

export interface CategoryRow {
  category: string;
  label: string;
  total: number;
  submitted: number;
  responses: number;
  interviews: number;
}

export type SkillCoverage = "have" | "related" | "missing";

export interface Observation {
  id: string;
  text: string;
  basis: string;
  action: { label: string; to: string; search?: Record<string, string> } | null;
}

export interface DashboardStats {
  range: DashboardRange;
  since: string | null;
  generated_at: string;
  jobs: JobStats;
  applications: ApplicationStats;
  charts: {
    applications_over_time: { interval: "week" | "month"; points: { period: string; submitted: number }[] };
    status_distribution: { status: ApplicationStatus; count: number }[];
    funnel: { stage: "submitted" | "response" | "interview" | "offer"; count: number }[];
    applications_by_category: CategoryRow[];
    jobs_by_location: { label: string; count: number }[];
    top_technologies: { skill: string; jobs: number; required_jobs: number; status: SkillCoverage }[];
  };
  observations: Observation[];
}

export interface AiSummary {
  summary: string;
  removed: string[];
  model: string;
  generated_at: string;
}

export type PrepCategory = "introduction" | "motivation" | "experience" | "role" | "technical" | "gap" | "behavioural";

export interface PrepQuestion {
  key: string;
  category: PrepCategory;
  question: string;
  reason: string;
  talking_points: string[];
  sample_answer: string | null;
}

export interface InterviewPrep {
  application_id: number;
  content: {
    job_title: string;
    company: string;
    questions: PrepQuestion[];
    gaps: { skill: string; required: boolean; related: string | null; suggestion: string }[];
    questions_to_ask: string[];
  };
  notes: Record<string, string>;
  warnings: string[];
  method: "rules" | "llm";
  model: string | null;
  generated_at: string;
  profile_changed: boolean;
}
