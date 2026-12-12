import type {
  AiStatus,
  ApplicationCreate,
  ApplicationDetail,
  ApplicationEvent,
  ApplicationEventType,
  ApplicationPatch,
  ApplicationStatus,
  ApplicationSummary,
  Reminder,
  ReminderSettings,
  ReminderWithApplication,
  AiSummary,
  CollectionRun,
  DashboardRange,
  DashboardStats,
  CollectionSettings,
  CvDocument,
  CvTemplate,
  CvUpload,
  DocumentContent,
  DocumentDetail,
  DocumentSummary,
  DocumentType,
  GenerateRequest,
  InterviewPrep,
  MatchDetail,
  MatchingStatus,
  MatchingWeights,
  Profile,
  Recommendation,
  JobDetail,
  JobFacets,
  JobSource,
  JobSummary,
  PageMeta,
  SessionInfo,
  SyncStatus,
} from "@/types/api";

import { apiRequest } from "./client";

export interface JobListParams {
  q?: string;
  city?: string;
  company?: string;
  source?: string;
  work_mode?: string;
  employment_type?: string;
  seniority?: string;
  language?: string;
  skill?: string;
  min_score?: number;
  recommendation?: string;
  graduate_friendly?: boolean;
  saved?: boolean;
  sort?: string;
  order?: string;
  page?: number;
  page_size?: number;
}

export const authApi = {
  me: () => apiRequest<SessionInfo>("/auth/me").then((r) => r.data),
  login: (email: string, password: string) =>
    apiRequest<SessionInfo>("/auth/login", { method: "POST", body: { email, password } }).then((r) => r.data),
  logout: () => apiRequest<{ logged_out: boolean }>("/auth/logout", { method: "POST", body: {} }),
};

export const jobsApi = {
  list: async (params: JobListParams, signal?: AbortSignal) => {
    const response = await apiRequest<JobSummary[]>("/jobs", { query: { ...params }, signal });
    return { items: response.data, meta: response.meta as unknown as PageMeta };
  },
  get: (id: number) => apiRequest<JobDetail>(`/jobs/${id}`).then((r) => r.data),
  facets: () => apiRequest<JobFacets>("/jobs/facets").then((r) => r.data),
  sync: (sources?: string[]) =>
    apiRequest<CollectionRun>("/jobs/sync", { method: "POST", body: sources ? { sources } : {} }).then((r) => r.data),
  match: (id: number) => apiRequest<MatchDetail>(`/jobs/${id}/match`).then((r) => r.data),
  analyze: (id: number, body: { requirements: boolean; explanation: boolean }) =>
    apiRequest<MatchDetail>(`/jobs/${id}/analyze`, { method: "POST", body }).then((r) => r.data),
  override: (id: number, body: { recommendation: Recommendation | null; note: string | null }) =>
    apiRequest<MatchDetail>(`/jobs/${id}/match`, { method: "PATCH", body }).then((r) => r.data),
  save: (id: number, note?: string) =>
    apiRequest<{ job_id: number }>(`/jobs/${id}/saved`, { method: "PUT", body: { note: note ?? null } }),
  unsave: (id: number) => apiRequest<{ removed: boolean }>(`/jobs/${id}/saved`, { method: "DELETE" }),
};

export const profileApi = {
  get: () => apiRequest<Profile | null>("/profile").then((r) => r.data),
  put: (profile: Profile) => apiRequest<Profile>("/profile", { method: "PUT", body: profile }).then((r) => r.data),
  cvs: () => apiRequest<CvDocument[]>("/profile/cv").then((r) => r.data),
  uploadCv: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return apiRequest<CvUpload>("/profile/cv", { method: "POST", body: form }).then((r) => r.data);
  },
  deleteCv: (id: number) => apiRequest<{ deleted: boolean }>(`/profile/cv/${id}`, { method: "DELETE" }),
  cvFileUrl: (id: number) => `/api/v1/profile/cv/${id}/file`,
};

export const matchingApi = {
  status: () => apiRequest<MatchingStatus>("/matching/status").then((r) => r.data),
  aiStatus: () => apiRequest<AiStatus>("/ai/status").then((r) => r.data),
  getSettings: () => apiRequest<{ weights: MatchingWeights }>("/settings/matching").then((r) => r.data),
  putSettings: (body: { weights: MatchingWeights }) =>
    apiRequest<{ weights: MatchingWeights }>("/settings/matching", { method: "PUT", body }).then((r) => r.data),
};

export const syncApi = {
  status: () => apiRequest<SyncStatus>("/sync/status").then((r) => r.data),
};

export const settingsApi = {
  getCollection: () => apiRequest<CollectionSettings>("/settings/collection").then((r) => r.data),
  putCollection: (body: CollectionSettings) =>
    apiRequest<CollectionSettings>("/settings/collection", { method: "PUT", body }).then((r) => r.data),
  sources: () => apiRequest<JobSource[]>("/sources").then((r) => r.data),
  updateSource: (key: string, body: { enabled?: boolean; config?: Record<string, unknown> }) =>
    apiRequest<JobSource>(`/sources/${encodeURIComponent(key)}`, { method: "PATCH", body }).then((r) => r.data),
};

export const documentsApi = {
  list: (params: { job_id?: number; type?: DocumentType }) =>
    apiRequest<DocumentSummary[]>("/documents", { query: { ...params } }).then((r) => r.data),
  get: (id: number) => apiRequest<DocumentDetail>(`/documents/${id}`).then((r) => r.data),
  templates: () => apiRequest<CvTemplate[]>("/documents/templates").then((r) => r.data),
  generate: (body: GenerateRequest) =>
    apiRequest<DocumentDetail>("/documents/generate", { method: "POST", body }).then((r) => r.data),
  saveVersion: (id: number, content: DocumentContent) =>
    apiRequest<DocumentDetail>(`/documents/${id}/versions`, { method: "POST", body: { content } }).then((r) => r.data),
  setApproval: (id: number, approved: boolean) =>
    apiRequest<DocumentDetail>(`/documents/${id}/approval`, { method: "PUT", body: { approved } }).then((r) => r.data),
  exportUrl: (id: number, format: "pdf" | "docx") => `/api/v1/documents/${id}/export?format=${format}`,
};

export const applicationsApi = {
  list: () => apiRequest<ApplicationSummary[]>("/applications").then((r) => r.data),
  get: (id: number) => apiRequest<ApplicationDetail>(`/applications/${id}`).then((r) => r.data),
  create: (body: ApplicationCreate) =>
    apiRequest<ApplicationDetail>("/applications", { method: "POST", body }).then((r) => r.data),
  update: (id: number, body: ApplicationPatch) =>
    apiRequest<ApplicationDetail>(`/applications/${id}`, { method: "PATCH", body }).then((r) => r.data),
  move: (id: number, status: ApplicationStatus, position: number) =>
    apiRequest<ApplicationSummary>(`/applications/${id}/move`, { method: "POST", body: { status, position } }).then(
      (r) => r.data,
    ),
  remove: (id: number) => apiRequest<{ deleted: boolean }>(`/applications/${id}`, { method: "DELETE" }),
  addEvent: (id: number, body: { event_type: ApplicationEventType; note: string | null; occurred_at?: string }) =>
    apiRequest<ApplicationEvent>(`/applications/${id}/events`, { method: "POST", body }).then((r) => r.data),
  addReminder: (id: number, body: { title: string; due_at: string }) =>
    apiRequest<Reminder>(`/applications/${id}/reminders`, { method: "POST", body }).then((r) => r.data),
};

export const remindersApi = {
  list: async (state: "open" | "done" | "all" = "open") => {
    const response = await apiRequest<ReminderWithApplication[]>("/reminders", { query: { state } });
    return { items: response.data, overdue: Number((response.meta as { overdue?: number } | undefined)?.overdue ?? 0) };
  },
  update: (id: number, body: { done?: boolean; due_at?: string; title?: string }) =>
    apiRequest<Reminder>(`/reminders/${id}`, { method: "PATCH", body }).then((r) => r.data),
  remove: (id: number) => apiRequest<{ deleted: boolean }>(`/reminders/${id}`, { method: "DELETE" }),
  getSettings: () => apiRequest<ReminderSettings>("/settings/reminders").then((r) => r.data),
  putSettings: (body: ReminderSettings) =>
    apiRequest<ReminderSettings>("/settings/reminders", { method: "PUT", body }).then((r) => r.data),
};

export const dashboardApi = {
  stats: (range: DashboardRange, signal?: AbortSignal) =>
    apiRequest<DashboardStats>("/dashboard/stats", { query: { range }, signal }).then((r) => r.data),
  aiSummary: (range: DashboardRange) =>
    apiRequest<AiSummary>("/dashboard/insights/ai", { method: "POST", body: { range } }).then((r) => r.data),
};

export const interviewApi = {
  get: (applicationId: number) =>
    apiRequest<InterviewPrep | null>(`/applications/${applicationId}/interview-prep`).then((r) => r.data),
  build: (applicationId: number, useAi: boolean) =>
    apiRequest<InterviewPrep>(`/applications/${applicationId}/interview-prep`, {
      method: "POST",
      body: { use_ai: useAi },
    }).then((r) => r.data),
  saveNotes: (applicationId: number, notes: Record<string, string>) =>
    apiRequest<InterviewPrep>(`/applications/${applicationId}/interview-prep/notes`, {
      method: "PATCH",
      body: { notes },
    }).then((r) => r.data),
};
