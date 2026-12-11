import { z } from "zod";

import type { CollectionSettings } from "@/types/api";

/** Splits "a, b\nc" into ["a", "b", "c"]. */
export function splitList(value: string): string[] {
  return value
    .split(/[\n,]/)
    .map((item) => item.trim())
    .filter(Boolean);
}

export const collectionFormSchema = z.object({
  auto_sync_enabled: z.boolean(),
  interval_hours: z.coerce
    .number({ error: "Enter a number" })
    .int("Whole hours only")
    .min(1, "At least 1 hour")
    .max(168, "At most 168 hours (one week)"),
  target_keywords: z.string().refine((v) => splitList(v).length > 0, "Add at least one keyword"),
  exclude_keywords: z.string(),
  countries: z
    .string()
    .refine((v) => splitList(v).every((c) => /^[a-zA-Z]{2}$/.test(c)), "Use two-letter country codes, e.g. DE, AT"),
  include_unknown_country: z.boolean(),
  inactive_after_days: z.coerce.number({ error: "Enter a number" }).int().min(3, "At least 3 days").max(90, "At most 90 days"),
});

export type CollectionFormInput = z.input<typeof collectionFormSchema>;
export type CollectionFormValues = z.output<typeof collectionFormSchema>;

export function toFormValues(settings: CollectionSettings): CollectionFormInput {
  return {
    ...settings,
    target_keywords: settings.target_keywords.join(", "),
    exclude_keywords: settings.exclude_keywords.join(", "),
    countries: settings.countries.join(", "),
  };
}

export function fromFormValues(values: CollectionFormValues): CollectionSettings {
  return {
    ...values,
    target_keywords: splitList(values.target_keywords),
    exclude_keywords: splitList(values.exclude_keywords),
    countries: splitList(values.countries).map((c) => c.toUpperCase()),
  };
}

export const BOARD_TOKEN_PATTERN = /^[a-z0-9][a-z0-9_-]{0,99}$/;
