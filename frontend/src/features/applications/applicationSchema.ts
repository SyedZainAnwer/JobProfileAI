import { z } from "zod";

import type { ApplicationDetail, ApplicationPatch, ApplicationStatus } from "@/types/api";

import { STATUSES } from "./labels";

const optional = (max: number) => z.string().trim().max(max, `At most ${max} characters`);
const url = z
  .string()
  .trim()
  .max(2000)
  .regex(/^(https?:\/\/\S+)?$/, "Start with https://");

export const applicationFormSchema = z.object({
  company: z.string().trim().min(1, "Company is required").max(255),
  job_title: z.string().trim().min(1, "Job title is required").max(500),
  job_url: url,
  applied_on: z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/),
  follow_up_on: z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/),
  cv_document_id: z.string(),
  cover_letter_document_id: z.string(),
  recruiter_name: optional(200),
  recruiter_email: z
    .string()
    .trim()
    .regex(/^([^@\s]+@[^@\s]+\.[^@\s]+)?$/, "Enter a valid e-mail address"),
  recruiter_phone: z
    .string()
    .trim()
    .regex(/^([0-9+()./ -]{5,50})?$/, "Digits, spaces and + ( ) / . - only"),
  next_interview_at: z.string().regex(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})?$/, "Pick a date and time"),
  interview_notes: optional(10_000),
  salary_offered: z.string().regex(/^(\d{1,9})?$/, "Whole amount, e.g. 55000"),
  salary_currency: z.string().regex(/^[A-Za-z]{3}$/, "Three-letter currency code"),
  notes: optional(10_000),
});

export type ApplicationFormValues = z.infer<typeof applicationFormSchema>;

const pad = (n: number) => String(n).padStart(2, "0");

/** ISO timestamp -> value for <input type="datetime-local"> in the browser's time zone. */
export function toLocalInput(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

/** datetime-local value (browser time zone) -> ISO with offset, or null. */
export function fromLocalInput(value: string): string | null {
  return value ? new Date(value).toISOString() : null;
}

export function toFormValues(a: ApplicationDetail): ApplicationFormValues {
  return {
    company: a.company,
    job_title: a.job_title,
    job_url: a.job_url ?? "",
    applied_on: a.applied_on ?? "",
    follow_up_on: a.follow_up_on ?? "",
    cv_document_id: a.cv_document ? String(a.cv_document.id) : "",
    cover_letter_document_id: a.cover_letter_document ? String(a.cover_letter_document.id) : "",
    recruiter_name: a.recruiter_name ?? "",
    recruiter_email: a.recruiter_email ?? "",
    recruiter_phone: a.recruiter_phone ?? "",
    next_interview_at: toLocalInput(a.next_interview_at),
    interview_notes: a.interview_notes ?? "",
    salary_offered: a.salary_offered != null ? String(Math.round(Number(a.salary_offered))) : "",
    salary_currency: a.salary_currency ?? "EUR",
    notes: a.notes ?? "",
  };
}

const orNull = (value: string) => (value.trim() ? value.trim() : null);
const idOrNull = (value: string) => (value ? Number(value) : null);

export function fromFormValues(v: ApplicationFormValues): ApplicationPatch {
  return {
    company: v.company.trim(),
    job_title: v.job_title.trim(),
    job_url: orNull(v.job_url),
    applied_on: orNull(v.applied_on),
    follow_up_on: orNull(v.follow_up_on),
    cv_document_id: idOrNull(v.cv_document_id),
    cover_letter_document_id: idOrNull(v.cover_letter_document_id),
    recruiter_name: orNull(v.recruiter_name),
    recruiter_email: orNull(v.recruiter_email),
    recruiter_phone: orNull(v.recruiter_phone),
    next_interview_at: fromLocalInput(v.next_interview_at),
    interview_notes: orNull(v.interview_notes),
    salary_offered: v.salary_offered ? Number(v.salary_offered) : null,
    salary_currency: v.salary_offered ? v.salary_currency.toUpperCase() : null,
    notes: orNull(v.notes),
  };
}

export const newApplicationSchema = z.object({
  company: z.string().trim().min(1, "Company is required").max(255),
  job_title: z.string().trim().min(1, "Job title is required").max(500),
  job_url: url,
  status: z.enum(STATUSES as [ApplicationStatus, ...ApplicationStatus[]]),
});

export type NewApplicationValues = z.infer<typeof newApplicationSchema>;
