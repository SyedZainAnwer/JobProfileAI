import { z } from "zod";

import type { MatchingWeights } from "@/types/api";

export const WEIGHT_FIELDS: { key: keyof MatchingWeights; label: string }[] = [
  { key: "technical", label: "Technical skills" },
  { key: "experience", label: "Relevant experience" },
  { key: "education", label: "Education & graduate eligibility" },
  { key: "location_language", label: "Location & language" },
  { key: "salary_employment", label: "Salary & employment type" },
];

const weight = z.coerce.number({ error: "Enter a number" }).int("Whole numbers only").min(0).max(100);

export const weightsSchema = z
  .object({
    technical: weight,
    experience: weight,
    education: weight,
    location_language: weight,
    salary_employment: weight,
  })
  .refine((w) => Object.values(w).reduce((a, b) => a + b, 0) === 100, {
    message: "The weights must add up to 100",
    path: ["technical"],
  });

export type WeightsInput = z.input<typeof weightsSchema>;
export type WeightsValues = z.output<typeof weightsSchema>;

export const DEFAULT_WEIGHTS: MatchingWeights = {
  technical: 35,
  experience: 25,
  education: 15,
  location_language: 15,
  salary_employment: 10,
};
