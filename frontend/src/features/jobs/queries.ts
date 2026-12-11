import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";

import { jobsApi, syncApi } from "@/services/api/endpoints";

import { PAGE_SIZE, type JobSearch } from "./search";

export const jobKeys = {
  all: ["jobs"] as const,
  list: (search: JobSearch) => ["jobs", "list", search] as const,
  detail: (id: number) => ["jobs", "detail", id] as const,
  facets: ["jobs", "facets"] as const,
  syncStatus: ["sync", "status"] as const,
};

export function useJobs(search: JobSearch) {
  return useQuery({
    queryKey: jobKeys.list(search),
    queryFn: ({ signal }) =>
      jobsApi.list(
        { ...search, order: search.sort === "title" || search.sort === "company" ? "asc" : "desc", page_size: PAGE_SIZE },
        signal,
      ),
    placeholderData: keepPreviousData,
  });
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
