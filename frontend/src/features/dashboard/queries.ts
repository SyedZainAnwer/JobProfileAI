import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";

import { dashboardApi } from "@/services/api/endpoints";
import type { DashboardRange } from "@/types/api";

export const dashboardKeys = {
  stats: (range: DashboardRange) => ["dashboard", "stats", range] as const,
};

/** Keeps the previous range's numbers on screen while the next range loads. */
export function useDashboardStats(range: DashboardRange) {
  return useQuery({
    queryKey: dashboardKeys.stats(range),
    queryFn: ({ signal }) => dashboardApi.stats(range, signal),
    placeholderData: keepPreviousData,
  });
}

export function useAiSummary() {
  return useMutation({ mutationFn: (range: DashboardRange) => dashboardApi.aiSummary(range) });
}
