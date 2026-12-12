import { Badge } from "@/components/ui/Badge";
import { cn } from "@/lib/cn";
import { RECOMMENDATION_LABELS, RECOMMENDATION_TONES } from "@/lib/format";
import type { MatchSummary } from "@/types/api";

const RING: Record<string, string> = {
  success: "border-success text-success",
  accent: "border-accent text-accent",
  warning: "border-warning text-warning",
  neutral: "border-line text-muted",
};

/** Score out of 100 plus the (possibly overridden) recommendation. Not a probability of being hired. */
export function MatchBadge({ match, className }: { match: MatchSummary | null; className?: string }) {
  if (!match) {
    return (
      <span className={cn("text-xs text-muted", className)} title="Not scored yet. Create your profile or wait for the worker.">
        Not scored
      </span>
    );
  }
  const tone = RECOMMENDATION_TONES[match.effective_recommendation];
  return (
    <div className={cn("flex items-center gap-2", className)}>
      <span
        className={cn("grid size-10 place-items-center rounded-full border-2 text-sm font-semibold tabular-nums", RING[tone])}
        aria-label={`Match score ${match.score} out of 100`}
        title={match.up_to_date ? undefined : "Being updated by the worker"}
      >
        {match.score}
      </span>
      <Badge tone={tone}>
        {RECOMMENDATION_LABELS[match.effective_recommendation]}
        {match.overridden && <span className="sr-only"> (your rating)</span>}
        {match.overridden && <span aria-hidden>·you</span>}
      </Badge>
    </div>
  );
}
