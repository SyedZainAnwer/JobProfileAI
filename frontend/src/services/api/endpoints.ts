import type {
  CollectionRun,
  CollectionSettings,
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
