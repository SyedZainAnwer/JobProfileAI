import { describe, expect, it } from "vitest";

import type { Profile } from "@/types/api";

import { dateToMonth, fromFormValues, monthToDate, profileFormSchema, splitLines, toFormValues } from "./profileSchema";

const profile: Profile = {
  full_name: "Alex Example",
  headline: "Developer",
  summary: null,
  location: "Ingolstadt",
  email: "alex@example.com",
  phone: null,
  links: ["https://github.com/alex-example"],
  target_titles: ["Frontend Developer", "Software Engineer"],
  preferred_locations: ["München"],
  preferred_countries: ["DE"],
  work_modes: ["remote", "hybrid"],
  employment_types: ["full_time"],
  willing_to_relocate: null,
  salary_min: "50000.00",
  salary_currency: "EUR",
  preferred_technologies: [],
  excluded_technologies: ["PHP"],
  excluded_companies: [],
  excluded_keywords: [],
  work_authorization: null,
  available_from: null,
  skills: [{ name: "React", level: null, category: "frontend" }, { name: "Python", level: "advanced" }],
  experiences: [
    {
      company: "Example GmbH",
      title: "Engineer",
      location: null,
      employment_type: "working_student",
      start_date: "2024-05-01",
      end_date: null,
      is_current: true,
      highlights: ["Built things", "Fixed things"],
      technologies: ["React", "Flask"],
    },
  ],
  education: [
    {
      institution: "Example University",
      degree: "B.Sc. Computer Science",
      degree_level: "bachelor",
      field_of_study: null,
      location: null,
      status: "in_progress",
      start_date: null,
      end_date: "2027-03-01",
      grade: null,
      highlights: [],
    },
  ],
  projects: [],
  languages: [{ language: "German", level: "a2" }],
};

describe("profile form mapping", () => {
  it("round-trips a profile without losing data", () => {
    const values = toFormValues(profile);
    expect(values.experiences[0]?.start).toBe("2024-05");
    expect(values.experiences[0]?.highlights).toBe("Built things\nFixed things");
    expect(values.salary_min).toBe("50000");
    const back = fromFormValues(profileFormSchema.parse(values));
    expect(back).toEqual({ ...profile, salary_min: 50000, skills: [profile.skills[0], { ...profile.skills[1], category: null }] });
  });

  it("starts empty profiles with sensible defaults", () => {
    const values = toFormValues(null);
    expect(values.preferred_countries).toBe("DE");
    expect(values.work_modes).toEqual(["remote", "hybrid", "onsite"]);
    expect(values.skills).toEqual([]);
  });

  it("rejects duplicates, bad dates and bad links", () => {
    const values = toFormValues(profile);
    values.skills.push({ name: "react", level: "", category: "" });
    values.experiences[0] = { ...values.experiences[0]!, is_current: false, start: "2025-01", end: "2024-01" };
    values.projects.push({ name: "X", role: "", description: "", url: "javascript:alert(1)", technologies: "", highlights: "" });
    const result = profileFormSchema.safeParse(values);
    expect(result.success).toBe(false);
    const paths = result.error!.issues.map((issue) => issue.path.join("."));
    expect(paths).toEqual(expect.arrayContaining(["skills.2.name", "experiences.0.end", "projects.0.url"]));
  });

  it("helpers", () => {
    expect(splitLines("- one\n\n• two\n three ")).toEqual(["one", "two", "three"]);
    expect(monthToDate("2027-03")).toBe("2027-03-01");
    expect(monthToDate("")).toBeNull();
    expect(dateToMonth("2027-03-01")).toBe("2027-03");
  });
});
