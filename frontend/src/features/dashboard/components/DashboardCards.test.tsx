import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";

import { AiSummaryCard } from "./AiSummaryCard";
import { ObservationsCard } from "./ObservationsCard";

afterEach(() => vi.unstubAllGlobals());

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("dashboard cards", () => {
  it("labels rule-based suggestions and shows what they are based on", async () => {
    renderWithProviders(
      <ObservationsCard
        observations={[
          {
            id: "skill_gap:GraphQL",
            text: "3 of your 4 best-matching jobs require GraphQL, which is not in your profile.",
            basis: "Required skills of 4 active jobs rated good or strong.",
            action: { label: "Jobs asking for GraphQL", to: "/jobs", search: { skill: "GraphQL" } },
          },
        ]}
      />,
    );
    expect(await screen.findByText("Derived from your data")).toBeInTheDocument();
    expect(screen.getByText(/Based on: Required skills of 4/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Jobs asking for GraphQL/ })).toHaveAttribute("href", "/jobs?skill=GraphQL");
  });

  it("writes an AI summary on request and lists removed sentences", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      json({
        data: {
          summary: "You track 12 active jobs.",
          removed: ["Removed an AI sentence that mentions Rust"],
          model: "qwen3:8b",
          generated_at: "2026-12-12T10:00:00Z",
        },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<AiSummaryCard range="30d" />);
    expect(await screen.findByText("AI-generated")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Write summary" }));
    expect(await screen.findByText("You track 12 active jobs.")).toBeInTheDocument();
    expect(screen.getByText("1 sentence(s) removed by the fact check")).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(String(url)).toContain("/dashboard/insights/ai");
    expect(JSON.parse(String(init.body))).toEqual({ range: "30d" });
  });

  it("shows the error when the model is unavailable", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(json({ error: { code: "llm_unavailable", message: "Ollama is not reachable." } }, 503)),
    );
    renderWithProviders(<AiSummaryCard range="90d" />);
    await userEvent.click(await screen.findByRole("button", { name: "Write summary" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Ollama is not reachable."));
  });
});
