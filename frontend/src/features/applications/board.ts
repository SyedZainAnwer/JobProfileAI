import type { ApplicationStatus, ApplicationSummary } from "@/types/api";

import { STATUSES } from "./labels";

export type Board = Record<ApplicationStatus, ApplicationSummary[]>;

export function groupByStatus(applications: ApplicationSummary[]): Board {
  const board = Object.fromEntries(STATUSES.map((s) => [s, [] as ApplicationSummary[]])) as Board;
  for (const application of applications) board[application.status].push(application);
  for (const status of STATUSES) board[status].sort((a, b) => a.position - b.position || a.id - b.id);
  return board;
}

/** The list after moving one card (optimistic update; the server renumbers the same way). */
export function moveCard(
  applications: ApplicationSummary[],
  id: number,
  status: ApplicationStatus,
  position: number,
): ApplicationSummary[] {
  const card = applications.find((a) => a.id === id);
  if (!card) return applications;
  const board = groupByStatus(applications.filter((a) => a.id !== id));
  const column = board[status];
  column.splice(Math.max(0, Math.min(position, column.length)), 0, { ...card, status });
  return STATUSES.flatMap((s) => board[s].map((a, index) => ({ ...a, position: index })));
}

export function isOverdue(iso: string | null | undefined, now: Date = new Date()): boolean {
  return iso != null && new Date(iso).getTime() <= now.getTime();
}
