import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { jobsApi, matchingApi, syncApi } from "@/services/api/endpoints";
import type { JobSummary, MatchDetail, Recommendation } from "@/types/api";

import { DEFAULT_SORT, PAGE_SIZE, type JobSearch } from "./search";

export const jobKeys = {
  all: ["jobs"] as const,
  list: (search: JobSearch) => ["jobs", "list", search] as const,
  detail: (id: number) => ["jobs", "detail", id] as const,
  facets: ["jobs", "facets"] as const,
  match: (id: number) => ["jobs", "match", id] as const,
  syncStatus: ["sync", "status"] as const,
  matchingStatus: ["matching", "status"] as const,
};

export function useJobs(search: JobSearch & { saved?: boolean }) {
  const sort = search.sort ?? DEFAULT_SORT;
  return useQuery({
    queryKey: jobKeys.list(search),
    queryFn: ({ signal }) =>
      jobsApi.list({ ...search, sort, order: sort === "title" || sort === "company" ? "asc" : "desc", page_size: PAGE_SIZE }, signal),
    placeholderData: keepPreviousData,
  });
}

/** Full match breakdown; 404 "no_profile" means there is no profile yet. */
export function useJobMatch(id: number) {
  return useQuery({ queryKey: jobKeys.match(id), queryFn: () => jobsApi.match(id), retry: false });
}

export function useAnalyzeJob(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { requirements: boolean; explanation: boolean }) => jobsApi.analyze(id, body),
    onSuccess: (data) => {
      queryClient.setQueryData(jobKeys.match(id), data);
      void queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
    },
  });
}

export function useOverrideRecommendation(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { recommendation: Recommendation | null; note: string | null }) => jobsApi.override(id, body),
    onSuccess: (data: MatchDetail) => {
      queryClient.setQueryData(jobKeys.match(id), data);
      void queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
      void queryClient.invalidateQueries({ queryKey: jobKeys.detail(id) });
    },
  });
}

/** Save / unsave with an optimistic update of the cached job. */
export function useToggleSaved(job: Pick<JobSummary, "id" | "saved">) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (save: boolean) => {
      if (save) await jobsApi.save(job.id);
      else await jobsApi.unsave(job.id);
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
      void queryClient.invalidateQueries({ queryKey: jobKeys.detail(job.id) });
    },
  });
}

/** How many jobs are scored against the current profile; polls while the worker is catching up. */
export function useMatchingStatus() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: jobKeys.matchingStatus,
    queryFn: matchingApi.status,
    refetchInterval: (q) => ((q.state.data?.pending_jobs ?? 0) > 0 ? 5_000 : 60_000),
  });
  const pending = query.data?.pending_jobs ?? null;
  const previous = useRef<number | null>(null);
  useEffect(() => {
    if (previous.current !== null && previous.current > 0 && pending === 0) {
      void queryClient.invalidateQueries({ queryKey: jobKeys.all });
    }
    previous.current = pending;
  }, [pending, queryClient]);
  return query;
}

export function useJob(id: number) {
  return useQuery({ queryKey: jobKeys.detail(id), queryFn: () => jobsApi.get(id) });
}

export function useJobFacets() {
  return useQuery({ queryKey: jobKeys.facets, queryFn: jobsApi.facets, staleTime: 60_000 });
}

/** Sync status; polls quickly while a run is queued or running. */
export function useSyncStatus() {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: jobKeys.syncStatus,
    queryFn: syncApi.status,
    refetchInterval: (q) => (q.state.data?.active_run ? 3_000 : 30_000),
  });

  // When an active run finishes, refresh job lists and facets.
  const activeRunId = query.data?.active_run?.id ?? null;
  const previous = useRef<number | null>(null);
  useEffect(() => {
    if (previous.current !== null && activeRunId === null) {
      void queryClient.invalidateQueries({ queryKey: jobKeys.all });
    }
    previous.current = activeRunId;
  }, [activeRunId, queryClient]);

  return query;
}

export function useStartSync() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => jobsApi.sync(),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: jobKeys.syncStatus }),
  });
}
