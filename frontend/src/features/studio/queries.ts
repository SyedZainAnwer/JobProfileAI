import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { documentsApi } from "@/services/api/endpoints";
import type { DocumentContent, DocumentDetail, GenerateRequest } from "@/types/api";

export const documentKeys = {
  all: ["documents"] as const,
  list: (jobId: number) => ["documents", "list", jobId] as const,
  detail: (id: number) => ["documents", "detail", id] as const,
  templates: ["documents", "templates"] as const,
};

export function useJobDocuments(jobId: number | undefined) {
  return useQuery({
    queryKey: documentKeys.list(jobId ?? 0),
    queryFn: () => documentsApi.list({ job_id: jobId }),
    enabled: jobId != null,
  });
}

export function useDocument(id: number | undefined) {
  return useQuery({
    queryKey: documentKeys.detail(id ?? 0),
    queryFn: () => documentsApi.get(id as number),
    enabled: id != null,
    retry: false,
  });
}

export function useTemplates() {
  return useQuery({ queryKey: documentKeys.templates, queryFn: documentsApi.templates, staleTime: Infinity });
}

function useStoreDocument() {
  const queryClient = useQueryClient();
  return (doc: DocumentDetail) => {
    queryClient.setQueryData(documentKeys.detail(doc.id), doc);
    void queryClient.invalidateQueries({ queryKey: documentKeys.list(doc.job_id) });
  };
}

export function useGenerateDocument() {
  const store = useStoreDocument();
  return useMutation({ mutationFn: (body: GenerateRequest) => documentsApi.generate(body), onSuccess: store });
}

export function useSaveVersion() {
  const store = useStoreDocument();
  return useMutation({
    mutationFn: ({ id, content }: { id: number; content: DocumentContent }) => documentsApi.saveVersion(id, content),
    onSuccess: store,
  });
}

export function useSetApproval() {
  const store = useStoreDocument();
  return useMutation({
    mutationFn: ({ id, approved }: { id: number; approved: boolean }) => documentsApi.setApproval(id, approved),
    onSuccess: store,
  });
}
