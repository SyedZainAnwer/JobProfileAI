import { CheckCircle2, Pencil, Sparkles } from "lucide-react";

import { Card, CardHeader } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/States";
import { cn } from "@/lib/cn";
import { formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { DocumentType } from "@/types/api";

import { DOC_TYPE_LABELS } from "../labels";
import { useJobDocuments } from "../queries";

export function VersionList({
  jobId,
  type,
  selected,
  onSelect,
}: {
  jobId: number;
  type: DocumentType;
  selected?: number;
  onSelect: (id: number) => void;
}) {
  const documents = useJobDocuments(jobId);
  const versions = (documents.data ?? []).filter((d) => d.doc_type === type);

  return (
    <Card>
      <CardHeader title="Versions" description={DOC_TYPE_LABELS[type]} />
      <div className="p-2">
        {documents.isPending ? (
          <Skeleton className="m-2 h-16" />
        ) : documents.isError ? (
          <p className="p-3 text-sm text-danger">{errorMessage(documents.error)}</p>
        ) : versions.length === 0 ? (
          <p className="p-3 text-sm text-muted">Nothing generated yet for this job.</p>
        ) : (
          <ul className="space-y-0.5">
            {versions.map((doc) => (
              <li key={doc.id}>
                <button
                  type="button"
                  aria-current={doc.id === selected || undefined}
                  onClick={() => onSelect(doc.id)}
                  className={cn(
                    "flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors",
                    doc.id === selected ? "bg-accent-soft text-fg" : "text-muted hover:bg-subtle hover:text-fg",
                  )}
                >
                  <span className="font-medium text-fg">v{doc.version}</span>
                  {doc.source === "edited" ? (
                    <Pencil aria-label="Edited" className="size-3.5" />
                  ) : doc.method === "llm" ? (
                    <Sparkles aria-label="Generated with AI" className="size-3.5" />
                  ) : null}
                  <span className="uppercase">{doc.language}</span>
                  <span className="ml-auto text-xs">{formatRelative(doc.created_at)}</span>
                  {doc.approved_at && <CheckCircle2 aria-label="Approved" className="size-4 text-success" />}
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
