import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { CollectionRun, RunSourceResult } from "@/types/api";

import { ActiveRunProgress, NextSyncInfo } from "./SyncPanel";

const counters = {
  fetched: 0,
  created: 0,
  updated: 0,
  unchanged: 0,
  duplicates: 0,
  filtered_out: 0,
  invalid: 0,
  failed_requests: 0,
  deactivated: 0,
};

function sourceResult(patch: Partial<RunSourceResult>): RunSourceResult {
  return {
    ...counters,
    status: "running",
    error_message: null,
    started_at: "2026-12-12T10:00:00Z",
    finished_at: null,
    source: { key: "arbeitnow", name: "Arbeitnow" },
    ...patch,
  };
}

function run(patch: Partial<CollectionRun>): CollectionRun {
  return {
    ...counters,
    id: 4,
    trigger: "manual",
    status: "running",
    requested_sources: null,
    error_message: null,
    created_at: "2026-12-12T10:00:00Z",
    started_at: "2026-12-12T10:00:00Z",
    finished_at: null,
    source_results: [],
    ...patch,
  };
}

describe("ActiveRunProgress", () => {
  it("shows a queued run as waiting for the worker", () => {
    render(
      <ActiveRunProgress run={run({ status: "queued", started_at: null })} />,
    );
    expect(
      screen.getByText("Sync queued, waiting for the worker…"),
    ).toBeInTheDocument();
  });

  it("shows live counters per source", () => {
    render(
      <ActiveRunProgress
        run={run({
          source_results: [
            sourceResult({ status: "success", fetched: 2716, created: 26 }),
            sourceResult({
              source: { key: "greenhouse", name: "Greenhouse job boards" },
              fetched: 450,
              created: 3,
            }),
          ],
        })}
      />,
    );

    expect(screen.getByText("Collecting jobs…")).toBeInTheDocument();
    expect(screen.getByText("2,716 processed · 26 new")).toBeInTheDocument();
    expect(screen.getByText("success")).toBeInTheDocument();
    expect(screen.getByText("450 processed · 3 new")).toBeInTheDocument();
  });
});

describe("NextSyncInfo", () => {
  const now = new Date("2026-12-12T10:00:00Z");

  it("shows when the next automatic sync starts", () => {
    render(<NextSyncInfo nextAt="2026-12-13T09:00:00Z" now={now} />);
    expect(
      screen.getByText("Next automatic sync in 23 hours"),
    ).toBeInTheDocument();
  });

  it("shows a past time as due now", () => {
    render(<NextSyncInfo nextAt="2026-12-12T09:00:00Z" now={now} />);
    expect(
      screen.getByText("Next automatic sync is due now"),
    ).toBeInTheDocument();
  });

  it("says when automatic sync is off", () => {
    render(<NextSyncInfo nextAt={null} now={now} />);
    expect(screen.getByText("Automatic sync is off")).toBeInTheDocument();
  });
});
