import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ExternalLink } from "lucide-react";

import { Field, Select } from "@/components/ui/Field";
import { MatchBadge } from "@/features/jobs/components/MatchBadge";
import { jobKeys } from "@/features/jobs/queries";
import { jobsApi } from "@/services/api/endpoints";
import type { JobSummary } from "@/types/api";

const label = (job: Pick<JobSummary, "title" | "company_name">) => `${job.title} – ${job.company_name}`;

/** Choose a job from your saved jobs or best matches. */
export function JobPicker({ jobId, onChange }: { jobId?: number; onChange: (jobId: number | undefined) => void }) {
  const saved = useQuery({
    queryKey: ["jobs", "studio-picker", "saved"],
    queryFn: () => jobsApi.list({ saved: true, sort: "score", order: "desc", page_size: 50 }),
  });
  const top = useQuery({
    queryKey: ["jobs", "studio-picker", "top"],
    queryFn: () => jobsApi.list({ sort: "score", order: "desc", page_size: 30 }),
  });
  const current = useQuery({
    queryKey: jobKeys.detail(jobId ?? 0),
    queryFn: () => jobsApi.get(jobId as number),
    enabled: jobId != null,
  });
  const job = jobId ? current.data : undefined;

  const savedJobs = saved.data?.items ?? [];
  const savedIds = new Set(savedJobs.map((j) => j.id));
  const topJobs = (top.data?.items ?? []).filter((j) => !savedIds.has(j.id));
  const listed = new Set([...savedJobs, ...topJobs].map((j) => j.id));

  return (
    <div className="space-y-3">
      <Field label="Job" hint="Your saved jobs first, then your best matches. Or open a job and choose “Application Studio”.">
        {(props) => (
          <Select
            {...props}
            value={jobId ?? ""}
            onChange={(event) => onChange(event.target.value ? Number(event.target.value) : undefined)}
          >
            <option value="">Choose a job…</option>
            {job && !listed.has(job.id) && <option value={job.id}>{label(job)}</option>}
            {savedJobs.length > 0 && (
              <optgroup label="Saved jobs">
                {savedJobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {label(j)}
                  </option>
                ))}
              </optgroup>
            )}
            {topJobs.length > 0 && (
              <optgroup label="Best matches">
                {topJobs.map((j) => (
                  <option key={j.id} value={j.id}>
                    {label(j)}
                  </option>
                ))}
              </optgroup>
            )}
          </Select>
        )}
      </Field>
      {job && (
        <div className="flex items-center justify-between gap-2 rounded-lg bg-subtle px-3 py-2 text-sm">
          <span className="min-w-0 truncate text-muted">
            {[job.company_name, job.city].filter(Boolean).join(" · ")}
          </span>
          <span className="flex shrink-0 items-center gap-2">
            <MatchBadge match={job.match} />
            <Link
              to="/jobs/$jobId"
              params={{ jobId: String(job.id) }}
              className="text-muted hover:text-fg"
              aria-label="Open job"
            >
              <ExternalLink aria-hidden className="size-4" />
            </Link>
          </span>
        </div>
      )}
    </div>
  );
}
