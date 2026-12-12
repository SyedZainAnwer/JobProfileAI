import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { applicationsApi, remindersApi } from "@/services/api/endpoints";
import type {
  ApplicationCreate,
  ApplicationDetail,
  ApplicationEventType,
  ApplicationPatch,
  ApplicationStatus,
  ApplicationSummary,
  ReminderSettings,
} from "@/types/api";

import { moveCard } from "./board";

export const applicationKeys = {
  all: ["applications"] as const,
  list: ["applications", "list"] as const,
  detail: (id: number) => ["applications", "detail", id] as const,
  reminders: (state: string) => ["reminders", state] as const,
  reminderSettings: ["settings", "reminders"] as const,
};

function useRefresh() {
  const queryClient = useQueryClient();
  return (detail?: ApplicationDetail) => {
    if (detail) queryClient.setQueryData(applicationKeys.detail(detail.id), detail);
    void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
    void queryClient.invalidateQueries({ queryKey: ["reminders"] });
    if (detail?.job_id) void queryClient.invalidateQueries({ queryKey: ["jobs", "detail", detail.job_id] });
  };
}

export function useApplications() {
  return useQuery({ queryKey: applicationKeys.list, queryFn: applicationsApi.list });
}

export function useApplication(id: number) {
  return useQuery({ queryKey: applicationKeys.detail(id), queryFn: () => applicationsApi.get(id), retry: false });
}

export function useCreateApplication() {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (body: ApplicationCreate) => applicationsApi.create(body), onSuccess: refresh });
}

export function useUpdateApplication(id: number) {
  const refresh = useRefresh();
  return useMutation({ mutationFn: (body: ApplicationPatch) => applicationsApi.update(id, body), onSuccess: refresh });
}

/** Kanban move with an optimistic update; rolls back if the server refuses. */
export function useMoveApplication() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, status, position }: { id: number; status: ApplicationStatus; position: number }) =>
      applicationsApi.move(id, status, position),
    onMutate: async ({ id, status, position }) => {
      await queryClient.cancelQueries({ queryKey: applicationKeys.list });
      const previous = queryClient.getQueryData<ApplicationSummary[]>(applicationKeys.list);
      if (previous) queryClient.setQueryData(applicationKeys.list, moveCard(previous, id, status, position));
      return { previous };
    },
    onError: (_error, _vars, context) => {
      if (context?.previous) queryClient.setQueryData(applicationKeys.list, context.previous);
    },
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
      void queryClient.invalidateQueries({ queryKey: ["reminders"] });
    },
  });
}

export function useDeleteApplication() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => applicationsApi.remove(id),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
      void queryClient.invalidateQueries({ queryKey: ["reminders"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useAddEvent(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { event_type: ApplicationEventType; note: string | null; occurred_at?: string }) =>
      applicationsApi.addEvent(id, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: applicationKeys.detail(id) }),
  });
}

export function useAddReminder(id: number) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { title: string; due_at: string }) => applicationsApi.addReminder(id, body),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
      void queryClient.invalidateQueries({ queryKey: ["reminders"] });
    },
  });
}

export function useReminders(state: "open" | "done" | "all" = "open") {
  return useQuery({ queryKey: applicationKeys.reminders(state), queryFn: () => remindersApi.list(state), refetchInterval: 5 * 60_000 });
}

function useReminderMutation<T>(fn: (vars: T) => Promise<unknown>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["reminders"] });
      void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
    },
  });
}

export function useUpdateReminder() {
  return useReminderMutation(({ id, ...body }: { id: number; done?: boolean; due_at?: string }) =>
    remindersApi.update(id, body),
  );
}

export function useDeleteReminder() {
  return useReminderMutation((id: number) => remindersApi.remove(id));
}

export function useReminderSettings() {
  return useQuery({ queryKey: applicationKeys.reminderSettings, queryFn: remindersApi.getSettings });
}

export function useSaveReminderSettings() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ReminderSettings) => remindersApi.putSettings(body),
    onSuccess: (data) => {
      queryClient.setQueryData(applicationKeys.reminderSettings, data);
      void queryClient.invalidateQueries({ queryKey: ["reminders"] });
      void queryClient.invalidateQueries({ queryKey: applicationKeys.all });
    },
  });
}
