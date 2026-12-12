import { Sparkles } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { errorMessage } from "@/services/api/client";
import type { DashboardRange } from "@/types/api";

import { useAiSummary } from "../queries";

/** On demand only: the local model reads the aggregate numbers; nothing is stored. */
export function AiSummaryCard({ range }: { range: DashboardRange }) {
  const summary = useAiSummary();
  const data = summary.data;
  return (
    <Card>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <Sparkles aria-hidden className="size-4 text-muted" />
            AI summary
            <Badge tone="accent">AI-generated</Badge>
          </span>
        }
        description="Written by your local model from the statistics only. Sentences with numbers or skills that are not in the statistics are removed."
        actions={
          <Button size="sm" variant="secondary" loading={summary.isPending} onClick={() => summary.mutate(range)}>
            {data ? "Write again" : "Write summary"}
          </Button>
        }
      />
      {(data || summary.isError) && (
        <div className="space-y-2 px-5 py-4 text-sm">
          {summary.isError ? (
            <p role="alert" className="text-danger">
              {errorMessage(summary.error)}
            </p>
          ) : data ? (
            <>
              <p className="text-fg">{data.summary || "Every sentence the model wrote was removed by the fact check."}</p>
              {data.removed.length > 0 && (
                <details className="text-xs text-muted">
                  <summary className="cursor-pointer">{data.removed.length} sentence(s) removed by the fact check</summary>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5">
                    {data.removed.map((r) => (
                      <li key={r}>{r}</li>
                    ))}
                  </ul>
                </details>
              )}
              <p className="text-xs text-muted">Model: {data.model}</p>
            </>
          ) : null}
        </div>
      )}
    </Card>
  );
}
