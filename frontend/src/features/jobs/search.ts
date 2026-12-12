import { z } from "zod";

/** URL search params for the Discover page. Invalid values fall back to defaults. */
export const jobSearchSchema = z.object({
  q: z.string().max(200).optional().catch(undefined),
  city: z.string().max(120).optional().catch(undefined),
  company: z.string().max(255).optional().catch(undefined),
  source: z.string().max(50).optional().catch(undefined),
  work_mode: z.enum(["remote", "hybrid", "onsite", "unknown"]).optional().catch(undefined),
  employment_type: z
    .enum(["full_time", "part_time", "internship", "working_student", "contract", "apprenticeship", "unknown"])
    .optional()
    .catch(undefined),
  seniority: z.enum(["intern", "junior", "mid", "senior", "lead", "unknown"]).optional().catch(undefined),
  language: z.enum(["en", "de"]).optional().catch(undefined),
  skill: z.string().max(100).optional().catch(undefined),
  recommendation: z.enum(["strong", "good", "possible", "low"]).optional().catch(undefined),
  graduate_friendly: z.boolean().optional().catch(undefined),
  sort: z.enum(["score", "published_at", "first_seen_at", "salary", "title", "company"]).optional().catch(undefined),
  page: z.coerce.number().int().min(1).max(10_000).optional().catch(undefined),
});

export type JobSearch = z.infer<typeof jobSearchSchema>;

export const PAGE_SIZE = 20;
export const DEFAULT_SORT = "score";

export function hasActiveFilters(search: JobSearch): boolean {
  const { page: _page, sort: _sort, ...filters } = search;
  return Object.values(filters).some((value) => value !== undefined && value !== "");
}
