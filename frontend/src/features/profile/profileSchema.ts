import { z } from "zod";

import { splitList } from "@/features/settings/settingsSchema";
import type { Profile } from "@/types/api";

/** "a\nb" -> ["a", "b"] (one item per line, for bullet points). */
export function splitLines(value: string): string[] {
  return value
    .split("\n")
    .map((line) => line.replace(/^\s*[-•*]\s*/, "").trim())
    .filter(Boolean);
}

/** "2025-05" (month input) -> "2025-05-01"; "" -> null. */
export function monthToDate(value: string): string | null {
  return /^\d{4}-\d{2}$/.test(value) ? `${value}-01` : null;
}

/** "2025-05-01" -> "2025-05" for month inputs. */
export function dateToMonth(value: string | null | undefined): string {
  return value ? value.slice(0, 7) : "";
}

const text = (max: number) => z.string().max(max, `At most ${max} characters`);
const required = (label: string, max = 200) => z.string().trim().min(1, `${label} is required`).max(max);
const month = z.string().regex(/^(\d{4}-\d{2})?$/, "Use the month picker");

const skillSchema = z.object({
  name: required("Skill", 100),
  level: z.enum(["", "beginner", "intermediate", "advanced", "expert"]),
  category: z.string(), // not edited here, kept so saving does not drop it
});

const experienceSchema = z
  .object({
    company: required("Company"),
    title: required("Job title"),
    location: text(200),
    employment_type: z.enum(["", "full_time", "part_time", "internship", "working_student", "contract", "apprenticeship"]),
    start: month,
    end: month,
    is_current: z.boolean(),
    highlights: text(6000),
    technologies: text(2000),
  })
  .refine((e) => e.is_current || !e.start || !e.end || e.end >= e.start, {
    path: ["end"],
    message: "End must be after start",
  });

const educationSchema = z
  .object({
    institution: required("Institution"),
    degree: required("Degree"),
    degree_level: z.enum(["", "vocational", "bachelor", "master", "phd", "other"]),
    field_of_study: text(200),
    location: text(200),
    status: z.enum(["in_progress", "completed", "discontinued", "unknown"]),
    start: month,
    end: month,
    grade: text(50),
    highlights: text(3000),
  })
  .refine((e) => !e.start || !e.end || e.end >= e.start, { path: ["end"], message: "End must be after start" });

const projectSchema = z.object({
  name: required("Project name"),
  role: text(200),
  description: text(2000),
  url: z.union([z.literal(""), z.string().regex(/^https?:\/\/\S+$/, "Use a full http(s):// link").max(1000)]),
  technologies: text(2000),
  highlights: text(3000),
});

const languageSchema = z.object({
  language: required("Language", 50),
  level: z.enum(["a1", "a2", "b1", "b2", "c1", "fluent", "c2", "native"]),
});

export const profileFormSchema = z
  .object({
    full_name: text(200),
    headline: text(200),
    location: text(200),
    email: z.string().trim().regex(/^([^@\s]+@[^@\s]+\.[^@\s]+)?$/, "Enter a valid e-mail address"),
    phone: z.string().trim().regex(/^([0-9+()./ -]{5,50})?$/, "Digits, spaces and + ( ) / . - only"),
    links: z
      .string()
      .refine((v) => splitLines(v).every((l) => /^https?:\/\/\S+$/.test(l)), "One URL per line, starting with https://")
      .refine((v) => splitLines(v).length <= 8, "At most 8 links"),
    summary: text(3000),
    target_titles: text(3000),
    preferred_locations: text(3000),
    preferred_countries: z
      .string()
      .refine((v) => splitList(v).every((c) => /^[a-zA-Z]{2}$/.test(c)), "Use two-letter country codes, e.g. DE, AT"),
    work_modes: z.array(z.enum(["remote", "hybrid", "onsite"])),
    employment_types: z.array(z.enum(["full_time", "part_time", "internship", "working_student", "contract", "apprenticeship"])),
    willing_to_relocate: z.enum(["", "yes", "no"]),
    salary_min: z.string().regex(/^(\d{1,9})?$/, "Whole euros, e.g. 50000"),
    salary_currency: z.string().regex(/^[A-Za-z]{3}$/, "Three-letter currency code"),
    preferred_technologies: text(3000),
    excluded_technologies: text(3000),
    excluded_companies: text(5000),
    excluded_keywords: text(3000),
    work_authorization: text(500),
    available_from: z.string().regex(/^(\d{4}-\d{2}-\d{2})?$/),
    skills: z.array(skillSchema).max(150),
    experiences: z.array(experienceSchema).max(30),
    education: z.array(educationSchema).max(10),
    projects: z.array(projectSchema).max(30),
    languages: z.array(languageSchema).max(15),
  })
  .superRefine((values, ctx) => {
    const seen = new Set<string>();
    values.skills.forEach((skill, index) => {
      const key = skill.name.trim().toLowerCase();
      if (key && seen.has(key)) ctx.addIssue({ code: "custom", path: ["skills", index, "name"], message: "Already listed" });
      seen.add(key);
    });
    const langs = new Set<string>();
    values.languages.forEach((lang, index) => {
      const key = lang.language.trim().toLowerCase();
      if (key && langs.has(key)) ctx.addIssue({ code: "custom", path: ["languages", index, "language"], message: "Already listed" });
      langs.add(key);
    });
  });

export type ProfileFormValues = z.infer<typeof profileFormSchema>;

export const EMPTY_EXPERIENCE: ProfileFormValues["experiences"][number] = {
  company: "",
  title: "",
  location: "",
  employment_type: "",
  start: "",
  end: "",
  is_current: false,
  highlights: "",
  technologies: "",
};

export const EMPTY_EDUCATION: ProfileFormValues["education"][number] = {
  institution: "",
  degree: "",
  degree_level: "",
  field_of_study: "",
  location: "",
  status: "unknown",
  start: "",
  end: "",
  grade: "",
  highlights: "",
};

export const EMPTY_PROJECT: ProfileFormValues["projects"][number] = {
  name: "",
  role: "",
  description: "",
  url: "",
  technologies: "",
  highlights: "",
};

const join = (values: string[] | undefined) => (values ?? []).join(", ");
const lines = (values: string[] | undefined) => (values ?? []).join("\n");
const orNull = (value: string) => (value.trim() ? value.trim() : null);

export function toFormValues(profile: Profile | null): ProfileFormValues {
  const p = profile;
  return {
    full_name: p?.full_name ?? "",
    headline: p?.headline ?? "",
    location: p?.location ?? "",
    email: p?.email ?? "",
    phone: p?.phone ?? "",
    links: lines(p?.links),
    summary: p?.summary ?? "",
    target_titles: join(p?.target_titles),
    preferred_locations: join(p?.preferred_locations),
    preferred_countries: join(p?.preferred_countries ?? ["DE"]),
    work_modes: p?.work_modes ?? ["remote", "hybrid", "onsite"],
    employment_types: p?.employment_types ?? ["full_time"],
    willing_to_relocate: p?.willing_to_relocate === true ? "yes" : p?.willing_to_relocate === false ? "no" : "",
    salary_min: p?.salary_min != null ? String(Math.round(Number(p.salary_min))) : "",
    salary_currency: p?.salary_currency ?? "EUR",
    preferred_technologies: join(p?.preferred_technologies),
    excluded_technologies: join(p?.excluded_technologies),
    excluded_companies: join(p?.excluded_companies),
    excluded_keywords: join(p?.excluded_keywords),
    work_authorization: p?.work_authorization ?? "",
    available_from: p?.available_from ?? "",
    skills: (p?.skills ?? []).map((s) => ({ name: s.name, level: s.level ?? "", category: s.category ?? "" })),
    experiences: (p?.experiences ?? []).map((e) => ({
      company: e.company,
      title: e.title,
      location: e.location ?? "",
      employment_type: e.employment_type && e.employment_type !== "unknown" ? e.employment_type : "",
      start: dateToMonth(e.start_date),
      end: dateToMonth(e.end_date),
      is_current: e.is_current,
      highlights: lines(e.highlights),
      technologies: join(e.technologies),
    })),
    education: (p?.education ?? []).map((e) => ({
      institution: e.institution,
      degree: e.degree,
      degree_level: e.degree_level ?? "",
      field_of_study: e.field_of_study ?? "",
      location: e.location ?? "",
      status: e.status,
      start: dateToMonth(e.start_date),
      end: dateToMonth(e.end_date),
      grade: e.grade ?? "",
      highlights: lines(e.highlights),
    })),
    projects: (p?.projects ?? []).map((project) => ({
      name: project.name,
      role: project.role ?? "",
      description: project.description ?? "",
      url: project.url ?? "",
      technologies: join(project.technologies),
      highlights: lines(project.highlights),
    })),
    languages: (p?.languages ?? []).map((l) => ({ language: l.language, level: l.level })),
  };
}

export function fromFormValues(values: ProfileFormValues): Profile {
  return {
    full_name: orNull(values.full_name),
    headline: orNull(values.headline),
    location: orNull(values.location),
    email: orNull(values.email),
    phone: orNull(values.phone),
    links: splitLines(values.links),
    summary: orNull(values.summary),
    target_titles: splitList(values.target_titles),
    preferred_locations: splitList(values.preferred_locations),
    preferred_countries: splitList(values.preferred_countries).map((c) => c.toUpperCase()),
    work_modes: values.work_modes,
    employment_types: values.employment_types,
    willing_to_relocate: values.willing_to_relocate === "" ? null : values.willing_to_relocate === "yes",
    salary_min: values.salary_min ? Number(values.salary_min) : null,
    salary_currency: values.salary_currency.toUpperCase(),
    preferred_technologies: splitList(values.preferred_technologies),
    excluded_technologies: splitList(values.excluded_technologies),
    excluded_companies: splitList(values.excluded_companies),
    excluded_keywords: splitList(values.excluded_keywords),
    work_authorization: orNull(values.work_authorization),
    available_from: values.available_from || null,
    skills: values.skills.map((s) => ({ name: s.name.trim(), level: s.level || null, category: s.category || null })),
    experiences: values.experiences.map((e) => ({
      company: e.company.trim(),
      title: e.title.trim(),
      location: orNull(e.location),
      employment_type: e.employment_type || null,
      start_date: monthToDate(e.start),
      end_date: e.is_current ? null : monthToDate(e.end),
      is_current: e.is_current,
      highlights: splitLines(e.highlights),
      technologies: splitList(e.technologies),
    })),
    education: values.education.map((e) => ({
      institution: e.institution.trim(),
      degree: e.degree.trim(),
      degree_level: e.degree_level || null,
      field_of_study: orNull(e.field_of_study),
      location: orNull(e.location),
      status: e.status,
      start_date: monthToDate(e.start),
      end_date: monthToDate(e.end),
      grade: orNull(e.grade),
      highlights: splitLines(e.highlights),
    })),
    projects: values.projects.map((project) => ({
      name: project.name.trim(),
      role: orNull(project.role),
      description: orNull(project.description),
      url: orNull(project.url),
      technologies: splitList(project.technologies),
      highlights: splitLines(project.highlights),
    })),
    languages: values.languages.map((l) => ({ language: l.language.trim(), level: l.level })),
  };
}
