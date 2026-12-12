import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";
import { ArrowRight, Search } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/States";
import { cn } from "@/lib/cn";
import { formatLocation, formatRelative } from "@/lib/format";
import { useDashboardStore } from "@/stores/dashboardStore";

import { RemindersCard } from "../applications/components/RemindersCard";
import { MatchBadge } from "../jobs/components/MatchBadge";
import { MatchingStatusBanner } from "../jobs/components/MatchingStatusBanner";
import { SyncPanel } from "../jobs/components/SyncPanel";
import { useJobs } from "../jobs/queries";
import { AiSummaryCard } from "./components/AiSummaryCard";
import {
  ApplicationsOverTime,
  ByCategory,
  Conversion,
  JobsByLocation,
  StatusDistribution,
  TopTechnologies,
} from "./components/DashboardCharts";
import { ObservationsCard } from "./components/ObservationsCard";
import { RangeFilter } from "./components/RangeFilter";
import { StatTile } from "./components/StatTile";
import { percent } from "./format";
import { useDashboardStats } from "./queries";

function Section({
  title,
  description,
  actions,
  children,
}: {
  title: string;
  description: string;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <section aria-label={title} className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-fg">{title}</h2>
          <p className="text-sm text-muted">{description}</p>
        </div>
        {actions}
      </div>
      {children}
    </section>
  );
}

export function DashboardPage() {
  const range = useDashboardStore((state) => state.range);
  const setRange = useDashboardStore((state) => state.setRange);
  const stats = useDashboardStats(range);
  const recent = useJobs({ sort: "first_seen_at" });
  const best = useJobs({ sort: "score" });
  const d = stats.data;
  const jobs = d?.jobs;
  const apps = d?.applications;

  return (
    <>
      <PageHeader title="Dashboard" description="Progress and effectiveness of your job search. All figures are counted from your data." />
      <div className="space-y-8">
        {stats.isError && <ErrorState error={stats.error} onRetry={() => void stats.refetch()} />}
        <Section title="Job discovery" description="Active jobs right now, without duplicates.">
          <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-5">
            <StatTile label="Active jobs" value={jobs?.active} hint={jobs && `${jobs.graduate_friendly} graduate-friendly`} />
            <StatTile label="New this week" value={jobs?.new_this_week} hint="First seen in the last 7 days" />
            <StatTile label="Matching your profile" value={jobs?.good_matches} hint={jobs && `${jobs.strong_matches} strong, rest good`} />
            <StatTile label="Saved jobs" value={jobs?.saved} />
            <StatTile label="Awaiting review" value={jobs?.awaiting_review} hint="Good matches not saved or tracked" />
          </div>
        </Section>
        <RemindersCard />
        <MatchingStatusBanner />
        {d && <ObservationsCard observations={d.observations} />}
        <AiSummaryCard range={range} />
        <Section
          title="Applications"
          description={d?.since ? `Applications submitted (or created, if not yet submitted) since ${d.since}.` : "All applications."}
          actions={<RangeFilter value={range} onChange={setRange} />}
        >
          <div className={cn("space-y-4 transition-opacity", stats.isPlaceholderData && "opacity-60")} aria-busy={stats.isFetching}>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              <StatTile label="Applications" value={apps?.total} hint={apps && `${apps.active} still open`} />
              <StatTile label="Submitted" value={apps?.submitted} />
              <StatTile label="Interviews" value={apps?.interviews} />
              <StatTile label="Offers" value={apps?.offers} />
              <StatTile label="Rejections" value={apps?.rejections} />
              <StatTile
                label="Response rate"
                value={apps && percent(apps.response_rate)}
                hint={apps && (apps.submitted ? `${apps.responses} of ${apps.submitted} submitted` : "Nothing submitted yet")}
              />
            </div>
            {d && (
              <div className="grid gap-4 lg:grid-cols-2">
                <ApplicationsOverTime data={d.charts.applications_over_time} />
                <Conversion funnel={d.charts.funnel} />
                <StatusDistribution rows={d.charts.status_distribution} />
                <ByCategory rows={d.charts.applications_by_category} />
              </div>
            )}
          </div>
        </Section>
        {d && (
          <Section title="Job market" description="What the active jobs ask for and where they are.">
            <div className="grid gap-4 lg:grid-cols-2">
              <TopTechnologies rows={d.charts.top_technologies} />
              <JobsByLocation rows={d.charts.jobs_by_location} />
            </div>
          </Section>
        )}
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
