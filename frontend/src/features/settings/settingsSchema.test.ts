import { describe, expect, it } from "vitest";

import { collectionFormSchema, fromFormValues, splitList, toFormValues } from "./settingsSchema";

const valid = {
  auto_sync_enabled: true,
  interval_hours: "24",
  target_keywords: "developer, engineer",
  exclude_keywords: "",
  countries: "de, AT",
  include_unknown_country: true,
  inactive_after_days: "14",
};

describe("collection settings form", () => {
  it("splits comma and newline separated lists", () => {
    expect(splitList(" react,\n python , ,typescript ")).toEqual(["react", "python", "typescript"]);
  });

  it("round-trips API values and normalises country codes", () => {
    const parsed = collectionFormSchema.parse(valid);
    expect(fromFormValues(parsed)).toEqual({
      auto_sync_enabled: true,
      interval_hours: 24,
      target_keywords: ["developer", "engineer"],
      exclude_keywords: [],
      countries: ["DE", "AT"],
      include_unknown_country: true,
      inactive_after_days: 14,
    });
    expect(toFormValues(fromFormValues(parsed)).countries).toBe("DE, AT");
  });

  it.each([
    [{ interval_hours: "0" }, "interval_hours"],
    [{ target_keywords: " , " }, "target_keywords"],
    [{ countries: "Germany" }, "countries"],
    [{ inactive_after_days: "1" }, "inactive_after_days"],
  ])("rejects invalid input %o", (patch, field) => {
    const result = collectionFormSchema.safeParse({ ...valid, ...patch });
    expect(result.success).toBe(false);
    expect(result.error?.issues.map((i) => i.path[0])).toContain(field);
  });
});
