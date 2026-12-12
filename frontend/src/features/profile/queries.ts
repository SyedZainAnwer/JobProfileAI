import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { profileApi } from "@/services/api/endpoints";
import type { Profile } from "@/types/api";

export const profileKeys = {
  profile: ["profile"] as const,
  cvs: ["profile", "cvs"] as const,
};

export function useProfile() {
  return useQuery({ queryKey: profileKeys.profile, queryFn: profileApi.get });
}

export function useSaveProfile() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (profile: Profile) => profileApi.put(profile),
    onSuccess: (data) => {
      queryClient.setQueryData(profileKeys.profile, data);
      // Scores are recomputed by the worker; refresh status and lists.
      void queryClient.invalidateQueries({ queryKey: ["matching"] });
      void queryClient.invalidateQueries({ queryKey: ["jobs"] });
    },
  });
}

export function useCvDocuments(enabled: boolean) {
  return useQuery({ queryKey: profileKeys.cvs, queryFn: profileApi.cvs, enabled });
}

export function useUploadCv() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (file: File) => profileApi.uploadCv(file),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: profileKeys.cvs }),
  });
}

export function useDeleteCv() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => profileApi.deleteCv(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: profileKeys.cvs }),
  });
}
