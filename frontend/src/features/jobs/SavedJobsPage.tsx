import { Link } from "@tanstack/react-router";
import { Bookmark } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Card } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/States";

import { JobCard } from "./components/JobCard";
import { useJobs } from "./queries";

export function SavedJobsPage() {
  const jobs = useJobs({ saved: true });

  return (
    <>
      <PageHeader title="Saved jobs" description="Jobs you bookmarked, best match first." />
      {jobs.isPending ? (
        <div className="space-y-3">
          {Array.from({ length: 3 }, (_, i) => (
            <Skeleton key={i} className="h-28 w-full" />
          ))}
        </div>
      ) : jobs.isError ? (
        <Card>
          <ErrorState error={jobs.error} onRetry={() => jobs.refetch()} />
        </Card>
      ) : jobs.data.items.length === 0 ? (
        <Card>
          <EmptyState
            icon={Bookmark}
            title="No saved jobs yet"
            description={
              <>
                Use “Save” on a job in{" "}
                <Link to="/jobs" className="text-accent hover:underline">
                  Discover jobs
                </Link>{" "}
                to keep it here.
              </>
            }
          />
        </Card>
      ) : (
        <div className="space-y-3">
          <p className="text-sm text-muted" aria-live="polite">
            {jobs.data.meta.total} saved {jobs.data.meta.total === 1 ? "job" : "jobs"}
            {jobs.data.meta.total_pages > 1 && " (showing the best 20)"}
          </p>
          {jobs.data.items.map((job) => (
            <JobCard key={job.id} job={job} />
          ))}
        </div>
      )}
    </>
  );
}
