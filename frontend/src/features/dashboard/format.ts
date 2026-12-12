import type { DashboardRange } from "@/types/api";

export const RANGE_OPTIONS: { value: DashboardRange; label: string }[] = [
  { value: "30d", label: "30 days" },
  { value: "90d", label: "90 days" },
  { value: "365d", label: "12 months" },
  { value: "all", label: "All time" },
];

export const SKILL_STATUS_LABELS = {
  have: "In your profile",
  related: "Related skill in your profile",
  missing: "Not in your profile",
} as const;

export const FUNNEL_LABELS = {
  response: "Got a response",
  interview: "Reached an interview",
  offer: "Received an offer",
} as const;

export function percent(rate: number | null): string {
  return rate === null ? "–" : `${Math.round(rate * 100)}%`;
}

function parseDay(iso: string): Date {
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1));
}

/** Axis label and full title for a week (starting Monday) or month bucket. */
export function periodLabels(iso: string, interval: "week" | "month"): { label: string; title: string } {
  const day = parseDay(iso);
  const opts = { timeZone: "UTC" } as const;
  if (interval === "month") {
    return {
      label: day.toLocaleDateString("en", { ...opts, month: "short", year: "2-digit" }),
      title: day.toLocaleDateString("en", { ...opts, month: "long", year: "numeric" }),
    };
  }
  return {
    label: day.toLocaleDateString("en", { ...opts, month: "short", day: "numeric" }),
    title: `Week of ${day.toLocaleDateString("en", { ...opts, month: "long", day: "numeric", year: "numeric" })}`,
  };
}
