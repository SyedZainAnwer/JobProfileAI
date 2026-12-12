import type {
  DegreeLevel,
  EducationStatus,
  EmploymentType,
  JobSummary,
  LanguageLevel,
  MatchStatus,
  Recommendation,
  Salary,
  Seniority,
  SkillLevel,
  WorkMode,
} from "@/types/api";

export type Tone = "neutral" | "accent" | "success" | "warning" | "danger";

export const RECOMMENDATION_LABELS: Record<Recommendation, string> = {
  strong: "Strong match",
  good: "Good match",
  possible: "Possible match",
  low: "Low priority",
};

export const RECOMMENDATION_TONES: Record<Recommendation, Tone> = {
  strong: "success",
  good: "accent",
  possible: "warning",
  low: "neutral",
};

export const MATCH_STATUS_LABELS: Record<MatchStatus, string> = {
  confirmed: "Confirmed match",
  partial: "Partial match",
  missing: "Not stated",
  mismatch: "Mismatch",
};

export const MATCH_STATUS_TONES: Record<MatchStatus, Tone> = {
  confirmed: "success",
  partial: "warning",
  missing: "neutral",
  mismatch: "danger",
};

export const SKILL_LEVEL_LABELS: Record<SkillLevel, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
  expert: "Expert",
};

export const LANGUAGE_LEVEL_LABELS: Record<LanguageLevel, string> = {
  a1: "A1",
  a2: "A2",
  b1: "B1",
  b2: "B2",
  c1: "C1",
  fluent: "Fluent",
  c2: "C2",
  native: "Native",
};

export const DEGREE_LEVEL_LABELS: Record<DegreeLevel, string> = {
  vocational: "Vocational training",
  bachelor: "Bachelor",
  master: "Master",
  phd: "PhD",
  other: "Other",
};

export const EDUCATION_STATUS_LABELS: Record<EducationStatus, string> = {
  in_progress: "In progress",
  completed: "Completed",
  discontinued: "Discontinued",
  unknown: "Not specified",
};

export const WORK_MODE_LABELS: Record<WorkMode, string> = {
  remote: "Remote",
  hybrid: "Hybrid",
  onsite: "On-site",
  unknown: "Work mode unknown",
};

export const EMPLOYMENT_LABELS: Record<EmploymentType, string> = {
  full_time: "Full-time",
  part_time: "Part-time",
  internship: "Internship",
  working_student: "Working student",
  contract: "Contract",
  apprenticeship: "Apprenticeship",
  unknown: "Type unknown",
};

export const SENIORITY_LABELS: Record<Seniority, string> = {
  intern: "Intern / student",
  junior: "Junior / graduate",
  mid: "Mid-level",
  senior: "Senior",
  lead: "Lead / principal",
  unknown: "Level unknown",
};

const RELATIVE = new Intl.RelativeTimeFormat("en", { numeric: "auto" });
const DATE = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

export function formatRelative(iso: string | null | undefined, now: Date = new Date()): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return null;
  const seconds = Math.round((date.getTime() - now.getTime()) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return RELATIVE.format(seconds, "second");
  if (abs < 3600) return RELATIVE.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return RELATIVE.format(Math.round(seconds / 3600), "hour");
  if (abs < 86400 * 30) return RELATIVE.format(Math.round(seconds / 86400), "day");
  return DATE.format(date);
}

export function formatDate(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : DATE.format(date);
}

const DATE_TIME = new Intl.DateTimeFormat("en-GB", {
  day: "numeric",
  month: "short",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
});

export function formatDateTime(iso: string | null | undefined): string | null {
  if (!iso) return null;
  const date = new Date(iso);
  return Number.isNaN(date.getTime()) ? null : DATE_TIME.format(date);
}

export function formatSalary(salary: Salary | null): string | null {
  if (!salary || (salary.min === null && salary.max === null)) return null;
  const currency = salary.currency ?? "EUR";
  const fmt = new Intl.NumberFormat("de-DE", { style: "currency", currency, maximumFractionDigits: 0 });
  const min = salary.min !== null ? fmt.format(Number(salary.min)) : null;
  const max = salary.max !== null ? fmt.format(Number(salary.max)) : null;
  const range = min && max && min !== max ? `${min} – ${max}` : (min ?? max);
  const period = salary.period ? ` / ${salary.period}` : "";
  return `${range}${period}`;
}

export function formatLocation(job: Pick<JobSummary, "city" | "location_raw" | "country">): string {
  if (job.city) return job.country && job.country !== "DE" ? `${job.city}, ${job.country}` : job.city;
  return job.location_raw ?? "Location unknown";
}
