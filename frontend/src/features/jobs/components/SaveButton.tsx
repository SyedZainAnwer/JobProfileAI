import { Bookmark, BookmarkCheck } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import type { JobSummary } from "@/types/api";

import { useToggleSaved } from "../queries";

export function SaveButton({ job, size = "sm" }: { job: Pick<JobSummary, "id" | "saved" | "title">; size?: "sm" | "md" }) {
  const toggle = useToggleSaved(job);
  // Optimistic: reflect the click immediately, fall back to server state on error.
  const [optimistic, setOptimistic] = useState<boolean | null>(null);
  const saved = toggle.isError || optimistic === null ? job.saved : optimistic;

  return (
    <Button
      variant={saved ? "secondary" : "ghost"}
      size={size}
      aria-pressed={saved}
      aria-label={saved ? `Remove ${job.title} from saved jobs` : `Save ${job.title}`}
      onClick={() => {
        setOptimistic(!saved);
        toggle.mutate(!saved, { onSettled: () => setOptimistic(null) });
      }}
      className="relative z-10"
    >
      {saved ? <BookmarkCheck aria-hidden className="size-4 text-accent" /> : <Bookmark aria-hidden className="size-4" />}
      {saved ? "Saved" : "Save"}
    </Button>
  );
}
