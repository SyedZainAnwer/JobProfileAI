import { Link, useNavigate } from "@tanstack/react-router";
import { Briefcase } from "lucide-react";

import { Button } from "@/components/ui/Button";
import { ApiError, errorMessage } from "@/services/api/client";
import type { JobDetail } from "@/types/api";

import { STATUS_LABELS } from "../labels";
import { useCreateApplication } from "../queries";

/** On a job page: start tracking it, or open its application. */
export function TrackButton({ job }: { job: Pick<JobDetail, "id" | "application"> }) {
  const create = useCreateApplication();
  const navigate = useNavigate();
  const open = (id: number) => void navigate({ to: "/applications/$applicationId", params: { applicationId: String(id) } });

  if (job.application) {
    return (
      <Link
        to="/applications/$applicationId"
        params={{ applicationId: String(job.application.id) }}
        className="inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-panel px-4 text-sm font-medium text-fg hover:bg-subtle"
      >
        <Briefcase aria-hidden className="size-4" /> Application: {STATUS_LABELS[job.application.status]}
      </Link>
    );
  }
  return (
    <>
      <Button
        variant="secondary"
        loading={create.isPending}
        onClick={() =>
          create.mutate(
            { job_id: job.id },
            {
              onSuccess: (created) => open(created.id),
              onError: (error) => {
                const details = error instanceof ApiError ? (error.details as { application_id?: number } | undefined) : undefined;
                const existing = details?.application_id;
                if (existing) open(existing);
              },
            },
          )
        }
      >
        {!create.isPending && <Briefcase aria-hidden className="size-4" />}
        Track application
      </Button>
      {create.isError && !(create.error instanceof ApiError && create.error.code === "already_tracked") && (
        <span role="alert" className="text-sm text-danger">
          {errorMessage(create.error)}
        </span>
      )}
    </>
  );
}
