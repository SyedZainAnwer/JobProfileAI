import { Link } from "@tanstack/react-router";
import { Info, RefreshCw } from "lucide-react";

import { useMatchingStatus } from "../queries";

/** Explains missing scores: no profile yet, or the worker is still scoring jobs. */
export function MatchingStatusBanner() {
  const status = useMatchingStatus();
  const data = status.data;
  if (!data) return null;

  if (!data.profile_exists) {
    return (
      <p role="status" className="flex items-start gap-2 rounded-lg bg-accent-soft px-3 py-2 text-sm text-accent">
        <Info aria-hidden className="mt-0.5 size-4 shrink-0" />
        <span>
          Jobs are not scored yet.{" "}
          <Link to="/profile" className="font-medium underline">
            Set up your profile
          </Link>{" "}
          to rank them by match.
        </span>
      </p>
    );
  }
  if (data.pending_jobs > 0) {
    return (
      <p role="status" className="flex items-start gap-2 rounded-lg bg-subtle px-3 py-2 text-sm text-muted">
        <RefreshCw aria-hidden className="mt-0.5 size-4 shrink-0 animate-spin" />
        <span>
          Scoring jobs against your profile: {data.scored_jobs.toLocaleString("en")} of{" "}
          {data.total_jobs.toLocaleString("en")} done. The background worker updates the rest.
          {!data.embeddings.available && " (Semantic similarity is off.)"}
        </span>
      </p>
    );
  }
  return null;
}
