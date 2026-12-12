import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { BarList } from "./BarList";
import { ChartCard } from "./ChartCard";
import { ColumnChart } from "./ColumnChart";
import { MeterList } from "./MeterList";

describe("charts", () => {
  it("BarList shows every value as text and scales bars to the largest", () => {
    render(
      <BarList
        unit="jobs"
        items={[
          { key: "a", label: "React", value: 8, tooltip: "In your profile" },
          { key: "b", label: "Docker", value: 4, emphasis: false },
          { key: "c", label: "Go", value: 0 },
        ]}
      />,
    );
    expect(screen.getByRole("listitem", { name: "React: 8 jobs" })).toBeInTheDocument();
    expect(screen.getByRole("listitem", { name: "Docker: 4 jobs" })).toHaveTextContent("4");
    expect(screen.getByRole("tooltip")).toHaveTextContent("In your profile");
    const docker = screen.getByRole("listitem", { name: "Docker: 4 jobs" }).querySelector("[aria-hidden]") as HTMLElement;
    expect(docker.className).toContain("bg-chart-muted");
    expect(docker.style.width).toBe("50%");
  });

  it("ColumnChart labels the peak and exposes every column to keyboard users", () => {
    render(
      <ColumnChart
        unit="submitted"
        columns={[
          { key: "1", label: "May 4", title: "Week of May 4", value: 1 },
          { key: "2", label: "May 11", title: "Week of May 11", value: 3 },
          { key: "3", label: "May 18", title: "Week of May 18", value: 0 },
        ]}
      />,
    );
    const columns = screen.getAllByRole("listitem");
    expect(columns).toHaveLength(3);
    expect(columns[1]).toHaveAttribute("tabindex", "0");
    expect(columns[1]).toHaveAccessibleName("Week of May 11: 3 submitted");
    expect(within(columns[1]!).getAllByText("3")[0]).toBeInTheDocument();
  });

  it("MeterList reports part of whole", () => {
    render(<MeterList items={[{ key: "r", label: "Got a response", part: 2, whole: 8 }]} />);
    const meter = screen.getByRole("meter", { name: "Got a response" });
    expect(meter).toHaveAttribute("aria-valuetext", "2 of 8");
    expect(screen.getByText("25%")).toBeInTheDocument();
  });

  it("ChartCard switches to a table view and shows the empty text", async () => {
    const { rerender } = render(
      <ChartCard title="Jobs by location" table={{ columns: ["Location", "Jobs"], rows: [["Berlin", 3]] }}>
        <p>chart body</p>
      </ChartCard>,
    );
    expect(screen.getByText("chart body")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Table" }));
    expect(screen.getByRole("table", { name: "Jobs by location" })).toHaveTextContent("Berlin3");
    expect(screen.getByRole("button", { name: "Chart" })).toHaveAttribute("aria-pressed", "true");

    rerender(
      <ChartCard title="Jobs by location" table={{ columns: ["Location", "Jobs"], rows: [] }} empty="No active jobs yet.">
        <p>chart body</p>
      </ChartCard>,
    );
    expect(screen.getByText("No active jobs yet.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Table" })).not.toBeInTheDocument();
  });
});
