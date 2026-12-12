import { Link } from "@tanstack/react-router";
import { ArrowRight, Lightbulb } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import type { Observation } from "@/types/api";

/** Suggestions computed by fixed rules from the statistics; each shows the numbers it is based on. */
export function ObservationsCard({ observations }: { observations: Observation[] }) {
  return (
    <Card>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <Lightbulb aria-hidden className="size-4 text-muted" />
            Suggestions
            <Badge>Derived from your data</Badge>
          </span>
        }
        description="Rule-based hints computed from the numbers on this page. They are suggestions, not statistics."
      />
      {observations.length === 0 ? (
        <p className="px-5 py-4 text-sm text-muted">Nothing stands out yet. Suggestions appear as jobs and applications add up.</p>
      ) : (
        <ul className="divide-y divide-line">
          {observations.map((o) => (
            <li key={o.id} className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 px-5 py-3">
              <div className="min-w-0 flex-1">
                <p className="text-sm text-fg">{o.text}</p>
                <p className="mt-0.5 text-xs text-muted">Based on: {o.basis}</p>
              </div>
              {o.action && (
                <Link
                  to={o.action.to as "/jobs"}
                  search={o.action.search as never}
                  className="flex shrink-0 items-center gap-1 text-sm text-accent hover:underline"
                >
                  {o.action.label} <ArrowRight aria-hidden className="size-4" />
                </Link>
              )}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
