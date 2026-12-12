import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { interviewApi } from "@/services/api/endpoints";
import type { InterviewPrep } from "@/types/api";

export const interviewKeys = {
  prep: (applicationId: number) => ["applications", "interview-prep", applicationId] as const,
};

export function useInterviewPrep(applicationId: number) {
  return useQuery({ queryKey: interviewKeys.prep(applicationId), queryFn: () => interviewApi.get(applicationId) });
}

export function useBuildInterviewPrep(applicationId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (useAi: boolean) => interviewApi.build(applicationId, useAi),
    onSuccess: (prep) => queryClient.setQueryData<InterviewPrep | null>(interviewKeys.prep(applicationId), prep),
  });
}

export function useSaveInterviewNotes(applicationId: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (notes: Record<string, string>) => interviewApi.saveNotes(applicationId, notes),
    onSuccess: (prep) => queryClient.setQueryData<InterviewPrep | null>(interviewKeys.prep(applicationId), prep),
  });
}
