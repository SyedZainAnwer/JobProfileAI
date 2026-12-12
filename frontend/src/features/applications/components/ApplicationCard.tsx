import { Link } from "@tanstack/react-router";
import { Bell, CalendarClock } from "lucide-react";

import { cn } from "@/lib/cn";
import { formatDate, formatDateTime, formatRelative } from "@/lib/format";
import type { ApplicationStatus, ApplicationSummary } from "@/types/api";

import { isOverdue } from "../board";
import { STATUS_LABELS, STATUSES } from "../labels";

interface ApplicationCardProps {
  application: ApplicationSummary;
  onMove: (status: ApplicationStatus) => void;
  onDragStart: () => void;
  onDropBefore: () => void;
}

export function ApplicationCard({ application: a, onMove, onDragStart, onDropBefore }: ApplicationCardProps) {
  const reminderOverdue = isOverdue(a.next_reminder?.due_at);
  return (
    <article
      draggable
      onDragStart={(event) => {
        event.dataTransfer.setData("text/plain", String(a.id));
        event.dataTransfer.effectAllowed = "move";
        onDragStart();
      }}
      onDragOver={(event) => event.preventDefault()}
      onDrop={(event) => {
        event.preventDefault();
        event.stopPropagation();
        onDropBefore();
      }}
      className="cursor-grab rounded-lg border border-line bg-panel p-3 shadow-sm active:cursor-grabbing"
    >
      <Link
        to="/applications/$applicationId"
        params={{ applicationId: String(a.id) }}
        className="block text-sm font-medium text-fg hover:text-accent"
      >
        {a.job_title}
      </Link>
      <p className="truncate text-sm text-muted">{a.company}</p>
      <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
        {a.match_score != null && <span title="Match score when tracked or applied">{a.match_score}%</span>}
        {a.applied_on && <span>Applied {formatDate(a.applied_on)}</span>}
        {a.next_interview_at && (
          <span className="flex items-center gap-1">
            <CalendarClock aria-hidden className="size-3.5" /> {formatDateTime(a.next_interview_at)}
          </span>
        )}
      </div>
      {a.next_reminder && (
        <p
          className={cn(
            "mt-2 flex items-center gap-1 rounded-md px-2 py-1 text-xs",
            reminderOverdue ? "bg-warning-soft text-warning" : "bg-subtle text-muted",
          )}
        >
          <Bell aria-hidden className="size-3.5 shrink-0" />
          <span className="truncate">
            {a.next_reminder.title} · {formatRelative(a.next_reminder.due_at)}
          </span>
        </p>
      )}
      <label className="mt-2 flex items-center gap-2 text-xs text-muted">
        <span className="sr-only">Move {a.job_title} to</span>
        <select
          value={a.status}
          onChange={(event) => onMove(event.target.value as ApplicationStatus)}
          className="w-full rounded-md border border-line bg-panel px-2 py-1 text-xs text-fg"
        >
          {STATUSES.map((s) => (
            <option key={s} value={s}>
              {STATUS_LABELS[s]}
            </option>
          ))}
        </select>
      </label>
    </article>
  );
}
