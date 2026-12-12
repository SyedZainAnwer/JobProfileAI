import { Link } from "@tanstack/react-router";
import { ArrowRight, Search } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState, Skeleton } from "@/components/ui/States";
import { formatLocation, formatRelative } from "@/lib/format";

import { RemindersCard } from "../applications/components/RemindersCard";
import { MatchBadge } from "../jobs/components/MatchBadge";
import { MatchingStatusBanner } from "../jobs/components/MatchingStatusBanner";
import { SyncPanel } from "../jobs/components/SyncPanel";
import { useJobs } from "../jobs/queries";

function Stat({ label, value }: { label: string; value: number | undefined }) {
  return (
    <Card className="p-5">
      <p className="text-sm text-muted">{label}</p>
      {value === undefined ? (
        <Skeleton className="mt-2 h-8 w-16" />
      ) : (
        <p className="mt-1 text-3xl font-semibold tracking-tight text-fg tabular-nums">{value.toLocaleString("en")}</p>
      )}
    </Card>
  );
}

export function DashboardPage() {
  const recent = useJobs({ sort: "first_seen_at" });
  const strong = useJobs({ recommendation: "strong" });
  const junior = useJobs({ graduate_friendly: true });
  const best = useJobs({ sort: "score" });

  return (
    <>
      <PageHeader title="Dashboard" description="Overview of your job search. Analytics arrive in Phase 5." />
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-3">
          <Stat label="Active jobs" value={recent.data?.meta.total} />
          <Stat label="Strong matches" value={strong.data?.meta.total} />
          <Stat label="Graduate-friendly roles" value={junior.data?.meta.total} />
        </div>
        <RemindersCard />
        <SyncPanel />
        <MatchingStatusBanner />
        {best.data && best.data.items.some((job) => job.match) && (
          <Card>
            <CardHeader
              title="Best matches"
              actions={
                <Link to="/jobs" className="flex items-center gap-1 text-sm text-accent hover:underline">
                  View all <ArrowRight aria-hidden className="size-4" />
                </Link>
              }
            />
            <ul className="divide-y divide-line">
              {best.data.items.slice(0, 5).map((job) => (
                <li key={job.id}>
                  <Link
                    to="/jobs/$jobId"
                    params={{ jobId: String(job.id) }}
                    className="flex items-center justify-between gap-4 px-5 py-3 hover:bg-subtle"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-fg">{job.title}</span>
                      <span className="block truncate text-xs text-muted">
                        {job.company_name} · {formatLocation(job)}
                      </span>
                    </span>
                    <MatchBadge match={job.match} className="shrink-0" />
                  </Link>
                </li>
              ))}
            </ul>
          </Card>
        )}
        <Card>
          <CardHeader
            title="Recently discovered"
            actions={
              <Link to="/jobs" search={{ sort: "first_seen_at" }} className="flex items-center gap-1 text-sm text-accent hover:underline">
                View all <ArrowRight aria-hidden className="size-4" />
              </Link>
            }
          />
          {recent.isPending ? (
            <div className="space-y-2 p-5">
              <Skeleton className="h-5 w-full" />
              <Skeleton className="h-5 w-full" />
            </div>
          ) : !recent.data || recent.data.items.length === 0 ? (
            <EmptyState icon={Search} title="No jobs yet" description="Run a sync to collect your first vacancies." />
          ) : (
            <ul className="divide-y divide-line">
              {recent.data.items.slice(0, 6).map((job) => (
                <li key={job.id}>
                  <Link
                    to="/jobs/$jobId"
                    params={{ jobId: String(job.id) }}
                    className="flex items-center justify-between gap-4 px-5 py-3 hover:bg-subtle"
                  >
                    <span className="min-w-0">
                      <span className="block truncate text-sm font-medium text-fg">{job.title}</span>
                      <span className="block truncate text-xs text-muted">
                        {job.company_name} · {formatLocation(job)}
                      </span>
                    </span>
                    <span className="shrink-0 text-xs text-muted">{formatRelative(job.first_seen_at)}</span>
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </>
  );
}
