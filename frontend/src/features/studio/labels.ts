import type { DocumentType } from "@/types/api";

export const DOC_TYPE_LABELS: Record<DocumentType, string> = {
  cv: "Tailored CV",
  cover_letter: "Cover letter",
  answers: "Application answers",
};

export const DOC_TYPES: DocumentType[] = ["cv", "cover_letter", "answers"];
