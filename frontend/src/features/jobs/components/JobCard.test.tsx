import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { renderWithProviders } from "@/test/utils";
import type { JobSummary } from "@/types/api";

import { JobCard } from "./JobCard";

const baseJob: JobSummary = {
  id: 7,
  title: "Frontend Developer (m/w/d)",
  company_name: "Example Software GmbH",
  location_raw: "München, Bayern, Deutschland",
  city: "München",
  country: "DE",
  work_mode: "hybrid",
  employment_type: "full_time",
  seniority: "junior",
  description_language: "de",
  salary: { min: "50000", max: "60000", currency: "EUR", period: "year" },
  published_at: new Date(Date.now() - 2 * 86_400_000).toISOString(),
  first_seen_at: new Date().toISOString(),
  is_active: true,
  duplicate_of_id: null,
  application_url: "https://example.test/apply",
  source: { key: "arbeitnow", name: "Arbeitnow" },
  match: null,
  saved: false,
  skills: [],
};

describe("JobCard", () => {
  it("shows the key facts and links to the detail page", async () => {
    renderWithProviders(<JobCard job={baseJob} />);

    const link = await screen.findByRole("link", { name: "Frontend Developer (m/w/d)" });
    expect(link).toHaveAttribute("href", "/jobs/7");
    expect(screen.getByText("Example Software GmbH")).toBeInTheDocument();
    expect(screen.getByText("München")).toBeInTheDocument();
    expect(screen.getByText("Hybrid")).toBeInTheDocument();
    expect(screen.getByText("Junior / graduate")).toBeInTheDocument();
    expect(screen.getByText("German listing")).toBeInTheDocument();
    expect(screen.getByText(/50\.000/)).toBeInTheDocument();
    expect(screen.getByText("Published 2 days ago")).toBeInTheDocument();
  });

  it("does not invent missing information", async () => {
    renderWithProviders(
      <JobCard
        job={{
          ...baseJob,
          salary: null,
          published_at: null,
          city: null,
          location_raw: null,
          work_mode: "unknown",
          employment_type: "unknown",
          seniority: "unknown",
          description_language: null,
        }}
      />,
    );

    expect(await screen.findByText("Publication date unknown")).toBeInTheDocument();
    expect(screen.getByText("Location unknown")).toBeInTheDocument();
    expect(screen.queryByText(/€/)).not.toBeInTheDocument();
    expect(screen.queryByText("Hybrid")).not.toBeInTheDocument();
    expect(screen.queryByText("German listing")).not.toBeInTheDocument();
  });
});
