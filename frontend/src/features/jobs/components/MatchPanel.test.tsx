import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";
import type { MatchDetail } from "@/types/api";

import { MatchPanel } from "./MatchPanel";

afterEach(() => vi.unstubAllGlobals());

const match: MatchDetail = {
  job_id: 5,
  score: 68,
  recommendation: "good",
  effective_recommendation: "good",
  coverage: 0.85,
  computed_at: new Date().toISOString(),
  up_to_date: true,
  semantic_similarity: null,
  breakdown: {
    version: "score-1",
    summary: "Good match. Fits on technical skills.",
    categories: [
      {
        key: "technical",
        label: "Technical skills",
        weight: 35,
        score: 75,
        status: "confirmed",
        components: [{ key: "required_skills", label: "Required skills", status: "partial", score: 75, detail: "You cover 3 of 4 required skills." }],
      },
      {
        key: "salary_employment",
        label: "Salary and employment preferences",
        weight: 10,
        score: null,
        status: "missing",
        components: [{ key: "salary", label: "Salary", status: "missing", score: null, detail: "No salary information." }],
      },
    ],
    matching_skills: [
      { skill: "React", via: null, required: true, credit: 1 },
      { skill: "Next.js", via: "React", required: true, credit: 0.5 },
    ],
    missing_skills: ["Kubernetes"],
    missing_optional_skills: ["AWS"],
    concerns: ["The description is in German, so German is probably needed."],
    missing_information: ["No salary information."],
    relevant_experience: ["Engineer at Example: built a React app"],
    caps: [],
    analysis_method: "rules",
  },
  analysis: null,
  ai_explanation: null,
  ai_explained_at: null,
  ai_explanation_outdated: false,
  override: { recommendation: null, note: null, at: null },
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });
}

describe("MatchPanel", () => {
  it("shows score, categories, skills, concerns and missing information", async () => {
    vi.stubGlobal("fetch", vi.fn().mockImplementation(() => Promise.resolve(json({ data: match }))));
    renderWithProviders(<MatchPanel jobId={5} />);

    expect(await screen.findByLabelText("Score 68 out of 100")).toBeInTheDocument();
    expect(screen.getByText("Good match. Fits on technical skills.")).toBeInTheDocument();
    expect(screen.getByText(/Based on 85% of the weighted criteria/)).toBeInTheDocument();
    expect(screen.getByText("Technical skills")).toBeInTheDocument();
    expect(screen.getByText("n/a")).toBeInTheDocument(); // missing category is not scored as 0
    expect(screen.getByText("(via React)")).toBeInTheDocument();
    expect(screen.getByText("Kubernetes")).toBeInTheDocument();
    expect(screen.getByText(/Engineer at Example: built a React app/)).toBeInTheDocument();
    expect(screen.getByText(/German is probably needed/)).toBeInTheDocument();
    expect(screen.getByText(/not counted against you/)).toBeInTheDocument();
    expect(screen.getByText(/not a probability of being hired/)).toBeInTheDocument();
  });

  it("asks to create a profile when there is none", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockImplementation(() =>
        Promise.resolve(json({ error: { code: "no_profile", message: "Create your profile to see match scores." } }, 404)),
      ),
    );
    renderWithProviders(<MatchPanel jobId={5} />);
    expect(await screen.findByRole("link", { name: "Create your profile" })).toHaveAttribute("href", "/profile");
  });

  it("explains when the local AI is not running", async () => {
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
      if (init?.method === "POST") {
        return Promise.resolve(json({ error: { code: "llm_unavailable", message: "Ollama is not reachable." } }, 503));
      }
      return Promise.resolve(json({ data: match }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<MatchPanel jobId={5} />);

    await userEvent.click(await screen.findByRole("button", { name: "Analyse with local AI" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ollama is not reachable.");
    expect(screen.getByRole("alert")).toHaveTextContent("matching still works without it");
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/jobs/5/analyze", expect.objectContaining({ method: "POST" }));
  });

  it("saves the user's own rating", async () => {
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
      if (init?.method === "PATCH") {
        const body = JSON.parse(String(init.body));
        return Promise.resolve(
          json({
            data: {
              ...match,
              effective_recommendation: body.recommendation,
              override: { recommendation: body.recommendation, note: body.note, at: new Date().toISOString() },
            },
          }),
        );
      }
      return Promise.resolve(json({ data: match }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<MatchPanel jobId={5} />);

    await userEvent.selectOptions(await screen.findByLabelText("Recommendation"), "strong");
    await userEvent.type(screen.getByLabelText("Note (optional)"), "Great team");
    await userEvent.click(screen.getByRole("button", { name: "Save rating" }));

    expect(await screen.findByText("Strong match (your rating)")).toBeInTheDocument();
    const patch = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH");
    expect(JSON.parse(String(patch![1].body))).toEqual({ recommendation: "strong", note: "Great team" });
  });
});
