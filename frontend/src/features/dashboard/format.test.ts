import { describe, expect, it } from "vitest";

import { percent, periodLabels } from "./format";

describe("dashboard format", () => {
  it("formats rates and missing rates", () => {
    expect(percent(0.5)).toBe("50%");
    expect(percent(0.333)).toBe("33%");
    expect(percent(null)).toBe("–");
  });

  it("labels weeks and months in UTC", () => {
    expect(periodLabels("2026-05-11", "week")).toEqual({ label: "May 11", title: "Week of May 11, 2026" });
    expect(periodLabels("2026-01-01", "month")).toEqual({ label: "Jan 26", title: "January 2026" });
  });
});
