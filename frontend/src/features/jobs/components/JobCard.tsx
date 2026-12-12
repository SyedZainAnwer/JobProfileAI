import { Link } from "@tanstack/react-router";
import { Building2, CalendarDays, Languages, MapPin, Wallet } from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import {
  EMPLOYMENT_LABELS,
  SENIORITY_LABELS,
  WORK_MODE_LABELS,
  formatLocation,
  formatRelative,
  formatSalary,
} from "@/lib/format";
import type { JobSummary } from "@/types/api";

import { MatchBadge } from "./MatchBadge";
import { SaveButton } from "./SaveButton";

export function JobCard({ job }: { job: JobSummary }) {
  const published = formatRelative(job.published_at);
  const salary = formatSalary(job.salary);

  return (
    <Card className="group relative p-5 transition-colors hover:border-accent/40">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <h3 className="text-base font-semibold text-fg">
            <Link
              to="/jobs/$jobId"
              params={{ jobId: String(job.id) }}
              className="after:absolute after:inset-0 after:content-[''] focus-visible:outline-none"
            >
              {job.title}
            </Link>
          </h3>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-muted">
            <Building2 aria-hidden className="size-3.5 shrink-0" />
            <span className="truncate">{job.company_name}</span>
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-3">
          <MatchBadge match={job.match} />
          <SaveButton job={job} />
        </div>
      </div>

      <dl className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm text-muted">
        <div className="flex items-center gap-1.5">
          <dt className="sr-only">Location</dt>
          <MapPin aria-hidden className="size-3.5" />
          <dd>{formatLocation(job)}</dd>
        </div>
        <div className="flex items-center gap-1.5">
          <dt className="sr-only">Published</dt>
          <CalendarDays aria-hidden className="size-3.5" />
          <dd>{published ? `Published ${published}` : "Publication date unknown"}</dd>
        </div>
        {salary && (
          <div className="flex items-center gap-1.5">
            <dt className="sr-only">Salary</dt>
            <Wallet aria-hidden className="size-3.5" />
            <dd>{salary}</dd>
          </div>
        )}
      </dl>

      <div className="mt-4 flex flex-wrap gap-1.5">
        {job.work_mode !== "unknown" && <Badge tone="accent">{WORK_MODE_LABELS[job.work_mode]}</Badge>}
        {job.employment_type !== "unknown" && <Badge>{EMPLOYMENT_LABELS[job.employment_type]}</Badge>}
        {job.seniority !== "unknown" && (
          <Badge tone={job.seniority === "junior" || job.seniority === "intern" ? "success" : "neutral"}>
            {SENIORITY_LABELS[job.seniority]}
          </Badge>
        )}
        {job.description_language === "de" && (
          <Badge tone="warning">
            <Languages aria-hidden className="size-3" />
            German listing
          </Badge>
        )}
        {!job.is_active && <Badge tone="danger">No longer listed</Badge>}
        <Badge tone="neutral">{job.source.name}</Badge>
      </div>

      {job.skills.length > 0 && (
        <p className="mt-3 text-xs text-muted">
          <span className="sr-only">Skills: </span>
          {job.skills.slice(0, 8).join(" · ")}
          {job.skills.length > 8 && ` · +${job.skills.length - 8}`}
        </p>
      )}
    </Card>
  );
}
