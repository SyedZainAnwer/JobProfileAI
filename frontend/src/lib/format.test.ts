import { describe, expect, it } from "vitest";

import { formatLocation, formatRelative, formatSalary } from "./format";

describe("formatSalary", () => {
  it("returns null when salary is unknown", () => {
    expect(formatSalary(null)).toBeNull();
    expect(formatSalary({ min: null, max: null, currency: null, period: null })).toBeNull();
  });

  it("formats a range with period", () => {
    const text = formatSalary({ min: "50000", max: "60000", currency: "EUR", period: "year" });
    expect(text).toMatch(/50\.000.*60\.000.*\/ year/);
  });

  it("formats a single value", () => {
    expect(formatSalary({ min: "55000", max: null, currency: "EUR", period: null })).toMatch(/55\.000/);
  });
});

describe("formatRelative", () => {
  const now = new Date("2026-12-11T12:00:00Z");

  it("handles missing and invalid dates", () => {
    expect(formatRelative(null, now)).toBeNull();
    expect(formatRelative("not-a-date", now)).toBeNull();
  });

  it("formats recent dates relatively", () => {
    expect(formatRelative("2026-12-11T10:00:00Z", now)).toBe("2 hours ago");
    expect(formatRelative("2026-12-08T12:00:00Z", now)).toBe("3 days ago");
  });
});

describe("formatLocation", () => {
  it("prefers the parsed city and hides DE", () => {
    expect(formatLocation({ city: "München", country: "DE", location_raw: "Munich, Germany" })).toBe("München");
    expect(formatLocation({ city: "Wien", country: "AT", location_raw: null })).toBe("Wien, AT");
  });

  it("falls back to raw text, then to an explicit unknown", () => {
    expect(formatLocation({ city: null, country: null, location_raw: "Remote" })).toBe("Remote");
    expect(formatLocation({ city: null, country: null, location_raw: null })).toBe("Location unknown");
  });
});
