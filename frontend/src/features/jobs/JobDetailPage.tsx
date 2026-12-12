import { Link, getRouteApi } from "@tanstack/react-router";
import { ArrowLeft, Building2, ExternalLink, FileText, MapPin } from "lucide-react";
import type { ReactNode } from "react";

import { Badge } from "@/components/ui/Badge";
import { Card, CardHeader } from "@/components/ui/Card";
import { ErrorState, Skeleton } from "@/components/ui/States";
import {
  EMPLOYMENT_LABELS,
  SENIORITY_LABELS,
  WORK_MODE_LABELS,
  formatDate,
  formatLocation,
  formatSalary,
} from "@/lib/format";
import { ApiError } from "@/services/api/client";

import { TrackButton } from "../applications/components/TrackButton";
import { MatchPanel } from "./components/MatchPanel";
import { SaveButton } from "./components/SaveButton";
import { SourceAttribution } from "./components/SourceAttribution";
import { useJob } from "./queries";

const route = getRouteApi("/jobs/$jobId");

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex justify-between gap-4 py-2 text-sm">
      <dt className="text-muted">{label}</dt>
      <dd className="text-right text-fg">{children}</dd>
    </div>
  );
}

const unknown = <span className="text-muted">Unknown</span>;

export function JobDetailPage() {
  const { jobId } = route.useParams();
  const job = useJob(Number(jobId));

  const back = (
    <Link to="/jobs" className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted hover:text-fg">
      <ArrowLeft aria-hidden className="size-4" /> Back to jobs
    </Link>
  );

  if (job.isPending) {
    return (
      <div className="space-y-4">
        {back}
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-4 w-1/3" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }
  if (job.isError) {
    const notFound = job.error instanceof ApiError && job.error.status === 404;
    return (
      <div>
        {back}
        <Card>
          {notFound ? (
            <ErrorState error={new Error("This job does not exist or was removed.")} />
          ) : (
            <ErrorState error={job.error} onRetry={() => job.refetch()} />
          )}
        </Card>
      </div>
    );
  }

  const data = job.data;
  const salary = formatSalary(data.salary);

  return (
    <div>
      {back}
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight text-fg">{data.title}</h1>
          <p className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-sm text-muted">
            <span className="flex items-center gap-1.5">
              <Building2 aria-hidden className="size-4" /> {data.company_name}
            </span>
            <span className="flex items-center gap-1.5">
              <MapPin aria-hidden className="size-4" /> {formatLocation(data)}
            </span>
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
        <SaveButton job={data} size="md" />
        <TrackButton job={data} />
        <Link
          to="/studio"
          search={{ jobId: data.id }}
          className="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-panel px-4 text-sm font-medium text-fg hover:bg-subtle"
        >
          <FileText aria-hidden className="size-4" /> Application Studio
        </Link>
        {data.application_url && (
          <a
            href={data.application_url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex h-10 items-center gap-2 rounded-lg bg-accent px-4 text-sm font-medium text-accent-fg hover:bg-accent-hover"
          >
            Open original listing <ExternalLink aria-hidden className="size-4" />
          </a>
        )}
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1fr_20rem]">
        <div className="min-w-0 space-y-5">
        <MatchPanel jobId={data.id} />
        <Card>
          <CardHeader title="Job description" />
          <div className="px-5 py-4">
            {data.description_text ? (
              <div className="text-sm leading-relaxed whitespace-pre-line text-fg">{data.description_text}</div>
            ) : (
              <p className="text-sm text-muted">The source did not provide a description.</p>
            )}
          </div>
        </Card>
        </div>

        <div className="space-y-5">
          <Card>
            <CardHeader title="Details" />
            <dl className="divide-y divide-line px-5 py-2">
              <Fact label="Work mode">
                {data.work_mode === "unknown" ? unknown : WORK_MODE_LABELS[data.work_mode]}
              </Fact>
              <Fact label="Job type">
                {data.employment_type === "unknown" ? unknown : EMPLOYMENT_LABELS[data.employment_type]}
              </Fact>
              <Fact label="Level">{data.seniority === "unknown" ? unknown : SENIORITY_LABELS[data.seniority]}</Fact>
              <Fact label="Salary">{salary ?? <span className="text-muted">Not stated</span>}</Fact>
              <Fact label="Listing language">
                {data.description_language === "de" ? "German" : data.description_language === "en" ? "English" : unknown}
              </Fact>
              <Fact label="Published">{formatDate(data.published_at) ?? unknown}</Fact>
              <Fact label="First discovered">{formatDate(data.first_seen_at)}</Fact>
              <Fact label="Last seen">{formatDate(data.last_seen_at)}</Fact>
              <Fact label="Source">{data.source.name}</Fact>
            </dl>
            {data.tags.length > 0 && (
              <div className="flex flex-wrap gap-1.5 border-t border-line px-5 py-4">
                {data.tags.map((tag) => (
                  <Badge key={tag}>{tag}</Badge>
                ))}
              </div>
            )}
          </Card>

          {data.skills.length > 0 && (
            <Card>
              <CardHeader title="Technologies in the posting" />
              <div className="flex flex-wrap gap-1.5 px-5 py-4">
                {data.skills.map((skill) => (
                  <Link key={skill} to="/jobs" search={{ skill }}>
                    <Badge className="hover:bg-accent-soft hover:text-accent">{skill}</Badge>
                  </Link>
                ))}
              </div>
            </Card>
          )}
        </div>
      </div>
      <SourceAttribution />
    </div>
  );
}
