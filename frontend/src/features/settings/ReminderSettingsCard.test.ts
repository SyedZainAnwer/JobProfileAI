import { describe, expect, it } from "vitest";

import { reminderSettingsSchema } from "./ReminderSettingsCard";

describe("reminder settings", () => {
  const valid = { follow_up_days: "7", review_after_days: "21", interview_hours_before: "24", hour_of_day: "9", timezone: "Europe/Berlin" };

  it("coerces numbers", () => {
    expect(reminderSettingsSchema.parse(valid)).toEqual({ ...valid, follow_up_days: 7, review_after_days: 21, interview_hours_before: 24, hour_of_day: 9 });
  });

  it("needs the review after the follow-up and sane ranges", () => {
    const result = reminderSettingsSchema.safeParse({ ...valid, review_after_days: "7", hour_of_day: "24" });
    expect(result.error?.issues.map((i) => i.path[0])).toEqual(["hour_of_day", "review_after_days"]);
  });
});
