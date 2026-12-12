import { Briefcase, Plus } from "lucide-react";
import { useMemo, useRef, useState } from "react";

import { PageHeader } from "@/components/layout/AppShell";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/States";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/services/api/client";
import type { ApplicationStatus } from "@/types/api";

import { groupByStatus } from "./board";
import { ApplicationCard } from "./components/ApplicationCard";
import { NewApplicationForm } from "./components/NewApplicationForm";
import { STATUS_LABELS, STATUSES } from "./labels";
import { useApplications, useMoveApplication } from "./queries";

export function ApplicationsPage() {
  const applications = useApplications();
  const move = useMoveApplication();
  const [adding, setAdding] = useState(false);
  const [filter, setFilter] = useState("");
  const [dropTarget, setDropTarget] = useState<ApplicationStatus | null>(null);
  const dragged = useRef<number | null>(null);

  const visible = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const all = applications.data ?? [];
    return q ? all.filter((a) => `${a.company} ${a.job_title}`.toLowerCase().includes(q)) : all;
  }, [applications.data, filter]);
  const board = groupByStatus(visible);

  const drop = (status: ApplicationStatus, position: number) => {
    const id = dragged.current;
    dragged.current = null;
    setDropTarget(null);
    if (id == null) return;
    // The target index counts the dragged card when it moves down within its own column.
    const from = board[status].findIndex((a) => a.id === id);
    const target = from !== -1 && from < position ? position - 1 : position;
    if (from === target) return;
    move.mutate({ id, status, position: target });
  };

  return (
    <>
      <PageHeader
        title="My applications"
        description="Drag cards between columns or use the status menu on a card. Nothing is sent anywhere."
        actions={
          <Button onClick={() => setAdding((v) => !v)} variant={adding ? "secondary" : "primary"}>
            <Plus aria-hidden className="size-4" /> Add application
          </Button>
        }
      />
      {adding && (
        <Card className="mb-4">
          <CardHeader
            title="Add an application"
            description="For a job that is not in JobPilot. To track a job from Discover, open it and choose “Track application”."
          />
          <NewApplicationForm onDone={() => setAdding(false)} />
        </Card>
      )}
      {move.isError && (
        <p role="alert" className="mb-3 text-sm text-danger">
          Could not move the card: {errorMessage(move.error)}
        </p>
      )}

      {applications.isPending ? (
        <Skeleton className="h-96 w-full" />
      ) : applications.isError ? (
        <Card>
          <ErrorState error={applications.error} onRetry={() => applications.refetch()} />
        </Card>
      ) : applications.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={Briefcase}
            title="No applications yet"
            description="Open a job and choose “Track application”, or add one by hand."
          />
        </Card>
      ) : (
        <>
          <Input
            type="search"
            aria-label="Filter applications"
            placeholder="Filter by company or title"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
            className="mb-4 max-w-sm"
          />
          <div className="-mx-4 overflow-x-auto px-4 pb-4">
            <div className="flex min-w-max gap-3">
              {STATUSES.map((status) => (
                <section
                  key={status}
                  aria-label={STATUS_LABELS[status]}
                  onDragOver={(event) => {
                    event.preventDefault();
                    setDropTarget(status);
                  }}
                  onDragLeave={() => setDropTarget((t) => (t === status ? null : t))}
                  onDrop={(event) => {
                    event.preventDefault();
                    drop(status, board[status].length);
                  }}
                  className={cn(
                    "flex w-64 shrink-0 flex-col rounded-xl border bg-subtle/60 p-2 transition-colors",
                    dropTarget === status ? "border-accent" : "border-transparent",
                  )}
                >
                  <h2 className="flex items-center justify-between px-1 pb-2 text-sm font-semibold text-fg">
                    {STATUS_LABELS[status]}
                    <span className="text-xs font-normal text-muted">{board[status].length}</span>
                  </h2>
                  <div className="flex min-h-24 flex-col gap-2">
                    {board[status].map((application, index) => (
                      <ApplicationCard
                        key={application.id}
                        application={application}
                        onDragStart={() => (dragged.current = application.id)}
                        onDropBefore={() => drop(status, index)}
                        onMove={(next) => move.mutate({ id: application.id, status: next, position: 0 })}
                      />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          </div>
        </>
      )}
    </>
  );
}
