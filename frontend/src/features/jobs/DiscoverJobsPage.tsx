import { getRouteApi } from "@tanstack/react-router";
import { ChevronLeft, ChevronRight, SearchX } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/States";

import { JobCard } from "./components/JobCard";
import { JobFilters } from "./components/JobFilters";
import { MatchingStatusBanner } from "./components/MatchingStatusBanner";
import { SourceAttribution } from "./components/SourceAttribution";
import { SyncPanel } from "./components/SyncPanel";
import { useJobFacets, useJobs } from "./queries";
import { hasActiveFilters, type JobSearch } from "./search";

const route = getRouteApi("/jobs");

export function DiscoverJobsPage() {
  const search = route.useSearch();
  const navigate = route.useNavigate();
  const jobs = useJobs(search);
  const facets = useJobFacets();

  const update = (patch: Partial<JobSearch>) =>
    navigate({ search: (prev) => ({ ...prev, ...patch, page: "page" in patch ? patch.page : undefined }) });

  const meta = jobs.data?.meta;
  const page = meta?.page ?? 1;

  return (
    <>
      <PageHeader
        title="Discover jobs"
        description="Vacancies from public job APIs, ranked by how well they match your profile."
      />
      <div className="space-y-5">
        <SyncPanel />
        <MatchingStatusBanner />
        <JobFilters search={search} facets={facets.data} onChange={update} onReset={() => navigate({ search: {} })} />

        <div aria-live="polite" className="text-sm text-muted">
          {meta && `${meta.total.toLocaleString("en")} ${meta.total === 1 ? "job" : "jobs"}`}
        </div>

        {jobs.isPending ? (
          <div className="space-y-3">
            {Array.from({ length: 4 }, (_, i) => (
              <Card key={i} className="space-y-3 p-5">
                <Skeleton className="h-5 w-1/2" />
                <Skeleton className="h-4 w-1/3" />
                <Skeleton className="h-4 w-2/3" />
              </Card>
            ))}
          </div>
        ) : jobs.isError ? (
          <Card>
            <ErrorState error={jobs.error} onRetry={() => jobs.refetch()} />
          </Card>
        ) : jobs.data.items.length === 0 ? (
          <Card>
            {hasActiveFilters(search) ? (
              <EmptyState
                icon={SearchX}
                title="No jobs match these filters"
                description="Try removing a filter or searching for a broader term."
                action={
                  <Button variant="secondary" onClick={() => navigate({ search: {} })}>
                    Clear filters
                  </Button>
                }
              />
            ) : (
              <EmptyState
                icon={SearchX}
                title="No jobs collected yet"
                description="Click “Sync jobs now” to collect vacancies from Arbeitnow and the configured Greenhouse boards."
              />
            )}
          </Card>
        ) : (
          <div className={jobs.isPlaceholderData ? "space-y-3 opacity-60 transition-opacity" : "space-y-3"}>
            {jobs.data.items.map((job) => (
              <JobCard key={job.id} job={job} />
            ))}
          </div>
        )}

        {meta && meta.total_pages > 1 && (
          <nav aria-label="Pagination" className="flex items-center justify-between">
            <Button variant="secondary" size="sm" disabled={page <= 1} onClick={() => update({ page: page - 1 })}>
              <ChevronLeft aria-hidden className="size-4" /> Previous
            </Button>
            <span className="text-sm text-muted">
              Page {page} of {meta.total_pages}
            </span>
            <Button
              variant="secondary"
              size="sm"
              disabled={page >= meta.total_pages}
              onClick={() => update({ page: page + 1 })}
            >
              Next <ChevronRight aria-hidden className="size-4" />
            </Button>
          </nav>
        )}

        <SourceAttribution />
      </div>
    </>
  );
}
