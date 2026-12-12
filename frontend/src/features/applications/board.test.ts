import { describe, expect, it } from "vitest";

import type { ApplicationStatus, ApplicationSummary } from "@/types/api";

import { groupByStatus, isOverdue, moveCard } from "./board";

const card = (id: number, status: ApplicationStatus, position: number): ApplicationSummary => ({
  id,
  job_id: null,
  company: `C${id}`,
  job_title: "Dev",
  status,
  position,
  match_score: null,
  applied_on: null,
  follow_up_on: null,
  next_interview_at: null,
  next_reminder: null,
  overdue_reminders: 0,
  updated_at: "2026-12-12T00:00:00Z",
});

const ids = (cards: ApplicationSummary[]) => cards.map((c) => c.id);

describe("board", () => {
  const cards = [card(1, "interested", 1), card(2, "interested", 0), card(3, "applied", 0)];

  it("groups cards by status in position order", () => {
    const board = groupByStatus(cards);
    expect(ids(board.interested)).toEqual([2, 1]);
    expect(ids(board.applied)).toEqual([3]);
    expect(board.offer).toEqual([]);
  });

  it("moves a card to another column and renumbers", () => {
    const board = groupByStatus(moveCard(cards, 2, "applied", 1));
    expect(ids(board.interested)).toEqual([1]);
    expect(ids(board.applied)).toEqual([3, 2]);
    expect(board.applied.map((c) => c.position)).toEqual([0, 1]);
    expect(board.applied[1]!.status).toBe("applied");
  });

  it("reorders within a column and clamps the position", () => {
    expect(ids(groupByStatus(moveCard(cards, 2, "interested", 99)).interested)).toEqual([1, 2]);
    expect(moveCard(cards, 42, "offer", 0)).toBe(cards);
  });

  it("detects overdue dates", () => {
    const now = new Date("2026-12-12T10:00:00Z");
    expect(isOverdue("2026-12-12T09:59:00Z", now)).toBe(true);
    expect(isOverdue("2026-12-13T00:00:00Z", now)).toBe(false);
    expect(isOverdue(null, now)).toBe(false);
  });
});
