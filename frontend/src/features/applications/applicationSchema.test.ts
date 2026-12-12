import { describe, expect, it } from "vitest";

import type { ApplicationDetail } from "@/types/api";

import {
  applicationFormSchema,
  fromFormValues,
  fromLocalInput,
  newApplicationSchema,
  toFormValues,
  toLocalInput,
} from "./applicationSchema";

const detail: ApplicationDetail = {
  id: 1,
  job_id: 4,
  company: "Acme",
  job_title: "Frontend Developer",
  status: "applied",
  position: 0,
  match_score: 72,
  applied_on: "2026-12-01",
  follow_up_on: null,
  next_interview_at: "2026-12-20T09:30:00Z",
  next_reminder: null,
  overdue_reminders: 0,
  updated_at: "2026-12-12T00:00:00Z",
  job_url: "https://example.com/job",
  description_snapshot: null,
  job_active: true,
  cv_document: { id: 9, doc_type: "cv", version: 2, language: "en", approved_at: null },
  cover_letter_document: null,
  recruiter_name: "Sam",
  recruiter_email: null,
  recruiter_phone: null,
  interview_notes: null,
  salary_offered: "55000.00",
  salary_currency: "EUR",
  notes: null,
  created_at: "2026-12-01T00:00:00Z",
  events: [],
  reminders: [],
};

describe("application form", () => {
  it("round-trips the editable fields", () => {
    const patch = fromFormValues(toFormValues(detail));
    expect(patch).toMatchObject({
      company: "Acme",
      applied_on: "2026-12-01",
      follow_up_on: null,
      cv_document_id: 9,
      cover_letter_document_id: null,
      recruiter_name: "Sam",
      next_interview_at: "2026-12-20T09:30:00.000Z",
      salary_offered: 55000,
      salary_currency: "EUR",
      notes: null,
    });
  });

  it("converts datetime-local values in the browser time zone", () => {
    expect(fromLocalInput(toLocalInput("2026-12-20T09:30:00Z"))).toBe("2026-12-20T09:30:00.000Z");
    expect(toLocalInput(null)).toBe("");
    expect(fromLocalInput("")).toBeNull();
  });

  it("validates e-mail, URL and salary", () => {
    const values = { ...toFormValues(detail), recruiter_email: "nope", job_url: "example.com", salary_offered: "55k" };
    const result = applicationFormSchema.safeParse(values);
    expect(result.error?.issues.map((i) => i.path[0])).toEqual(["job_url", "recruiter_email", "salary_offered"]);
  });

  it("drops the currency when no salary is entered", () => {
    expect(fromFormValues({ ...toFormValues(detail), salary_offered: "" }).salary_currency).toBeNull();
  });

  it("requires company and title for a new application", () => {
    expect(newApplicationSchema.safeParse({ company: "", job_title: "x", job_url: "", status: "applied" }).success).toBe(
      false,
    );
    expect(newApplicationSchema.safeParse({ company: "A", job_title: "B", job_url: "", status: "applied" }).success).toBe(
      true,
    );
  });
});
