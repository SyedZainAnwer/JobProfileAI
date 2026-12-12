import { Link } from "@tanstack/react-router";

import { Card, CardHeader } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/States";
import { errorMessage } from "@/services/api/client";

import { useReminders } from "../queries";
import { ReminderRow } from "./RemindersPanel";

const WEEK = 7 * 24 * 3600 * 1000;

/** Dashboard: reminders that are due or due within a week. */
export function RemindersCard() {
  const reminders = useReminders("open");
  const soon = (reminders.data?.items ?? []).filter((r) => new Date(r.due_at).getTime() <= Date.now() + WEEK);

  return (
    <Card>
      <CardHeader
        title="Reminders"
        description={reminders.data?.overdue ? `${reminders.data.overdue} due now` : "Due within the next 7 days"}
        actions={
          <Link to="/applications" className="text-sm text-accent hover:underline">
            Applications
          </Link>
        }
      />
      <div className="px-5 py-2">
        {reminders.isPending ? (
          <Skeleton className="my-3 h-12 w-full" />
        ) : reminders.isError ? (
          <p className="py-3 text-sm text-danger">{errorMessage(reminders.error)}</p>
        ) : soon.length === 0 ? (
          <p className="py-3 text-sm text-muted">Nothing due this week.</p>
        ) : (
          <ul className="divide-y divide-line">
            {soon.slice(0, 8).map((r) => (
              <ReminderRow
                key={r.id}
                reminder={r}
                context={
                  <Link
                    to="/applications/$applicationId"
                    params={{ applicationId: String(r.application.id) }}
                    className="block truncate text-xs text-accent hover:underline"
                  >
                    {r.application.job_title} · {r.application.company}
                  </Link>
                }
              />
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
