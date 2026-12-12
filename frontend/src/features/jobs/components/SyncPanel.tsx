import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  Clock,
  RefreshCw,
  XCircle,
} from "lucide-react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/States";
import { formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { CollectionRun, RunStatus } from "@/types/api";

import { useStartSync, useSyncStatus } from "../queries";

const STATUS_TONE: Record<
  RunStatus,
  "success" | "warning" | "danger" | "accent" | "neutral"
> = {
  success: "success",
  partial: "warning",
  failed: "danger",
  running: "accent",
  queued: "neutral",
};

function RunSummary({ run }: { run: CollectionRun }) {
  const problems = run.source_results.filter((r) => r.error_message);
  return (
    <div className="space-y-2">
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
        <Badge tone={STATUS_TONE[run.status]}>{run.status}</Badge>
        <span>{formatRelative(run.finished_at ?? run.started_at)}</span>
        <span>
          <strong className="font-medium text-fg">{run.created}</strong> new
        </span>
        <span>{run.updated} updated</span>
        <span>{run.duplicates} duplicates skipped</span>
        <span>{run.filtered_out} not matching target roles</span>
        {run.failed_requests > 0 && (
          <span className="text-danger">
            {run.failed_requests} failed requests
          </span>
        )}
      </p>
      {problems.length > 0 && (
        <details className="group text-sm">
          <summary className="flex cursor-pointer list-none items-center gap-1 text-muted hover:text-fg">
            <ChevronDown
              aria-hidden
              className="size-4 transition-transform group-open:rotate-180"
            />
            Source details ({problems.length})
          </summary>
          <ul className="mt-2 space-y-1.5 pl-5">
            {problems.map((r) => (
              <li key={r.source.key} className="flex gap-2">
                {r.status === "failed" ? (
                  <XCircle
                    aria-hidden
                    className="mt-0.5 size-4 shrink-0 text-danger"
                  />
                ) : (
                  <AlertTriangle
                    aria-hidden
                    className="mt-0.5 size-4 shrink-0 text-warning"
                  />
                )}
                <span>
                  <span className="font-medium text-fg">{r.source.name}:</span>{" "}
                  <span className="break-words text-muted">
                    {r.error_message}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </details>
      )}
    </div>
  );
}

/** Live progress of a queued or running collection run (counters are saved every 50 listings). */
export function ActiveRunProgress({ run }: { run: CollectionRun }) {
  if (run.status === "queued") {
    return (
      <p className="flex items-center gap-2 text-sm text-muted">
        <RefreshCw aria-hidden className="size-4 animate-spin text-accent" />
        Sync queued, waiting for the worker…
      </p>
    );
  }
  return (
    <div className="space-y-1.5" aria-live="polite">
      <p className="flex items-center gap-2 text-sm text-muted">
        <RefreshCw aria-hidden className="size-4 animate-spin text-accent" />
        Collecting jobs…
      </p>
      {run.source_results.length > 0 && (
        <ul className="space-y-1 pl-6 text-sm text-muted">
          {run.source_results.map((r) => (
            <li
              key={r.source.key}
              className="flex flex-wrap items-center gap-x-2"
            >
              <span className="font-medium text-fg">{r.source.name}</span>
              {r.status === "running" ? (
                <span>
                  {r.fetched.toLocaleString("en")} processed ·{" "}
                  {r.created.toLocaleString("en")} new
                </span>
              ) : (
                <>
                  <Badge tone={STATUS_TONE[r.status]}>{r.status}</Badge>
                  <span>
                    {r.fetched.toLocaleString("en")} processed ·{" "}
                    {r.created.toLocaleString("en")} new
                  </span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** "Next automatic sync in 23 hours" / "due now" / "off", from `next_scheduled_sync_at`. */
export function NextSyncInfo({
  nextAt,
  now = new Date(),
}: {
  nextAt: string | null;
  now?: Date;
}) {
  let text: string;
  if (!nextAt) {
    text = "Automatic sync is off";
  } else if (new Date(nextAt).getTime() <= now.getTime()) {
    text = "Next automatic sync is due now";
  } else {
    text = `Next automatic sync ${formatRelative(nextAt, now)}`;
  }
  return (
    <p className="flex items-center gap-1.5 text-xs text-muted">
      <Clock aria-hidden className="size-3.5" />
      <span title={nextAt ? new Date(nextAt).toLocaleString() : undefined}>
        {text}
      </span>
    </p>
  );
}

export function SyncPanel() {
  const status = useSyncStatus();
  const startSync = useStartSync();
  const active = status.data?.active_run;
  const latest = status.data?.latest_run;
  const lastSuccess = status.data?.last_successful_run;

  return (
    <Card className="p-4">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 flex-1 space-y-2">
          <h2 className="text-sm font-semibold text-fg">Job collection</h2>
          {status.isPending ? (
            <Skeleton className="h-5 w-72" />
          ) : status.isError ? (
            <p className="text-sm text-danger">{errorMessage(status.error)}</p>
          ) : active ? (
            <ActiveRunProgress run={active} />
          ) : latest ? (
            <RunSummary run={latest} />
          ) : (
            <p className="text-sm text-muted">No collection has run yet.</p>
          )}
          {lastSuccess && latest && lastSuccess.id !== latest.id && (
            <p className="flex items-center gap-1.5 text-xs text-muted">
              <CheckCircle2 aria-hidden className="size-3.5 text-success" />
              Last successful sync {formatRelative(lastSuccess.finished_at)}
            </p>
          )}
          {status.data && !active && (
            <NextSyncInfo nextAt={status.data.next_scheduled_sync_at} />
          )}
          {status.data && !status.data.worker.online && (
            <p
              role="status"
              className="flex items-start gap-2 rounded-lg bg-warning-soft px-3 py-2 text-sm text-warning"
            >
              <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
              <span>
                The background worker is not running, so syncs stay queued.
                Start it with{" "}
                <code className="font-mono">flask scheduler run</code>.
              </span>
            </p>
          )}
          {startSync.isError && (
            <p className="text-sm text-danger">
              {errorMessage(startSync.error)}
            </p>
          )}
        </div>
        <Button
          onClick={() => startSync.mutate()}
          loading={startSync.isPending}
          disabled={Boolean(active)}
        >
          {!startSync.isPending && <RefreshCw aria-hidden className="size-4" />}
          Sync jobs now
        </Button>
      </div>
    </Card>
  );
}
