import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";

import { MatchBadge } from "./MatchBadge";
import { SaveButton } from "./SaveButton";

afterEach(() => vi.unstubAllGlobals());

describe("SaveButton", () => {
  it("saves with PUT and shows the saved state immediately", async () => {
    const fetchMock = vi.fn().mockImplementation(() => new Promise(() => {})); // never resolves: optimistic state
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<SaveButton job={{ id: 3, saved: false, title: "Dev" }} />);

    await userEvent.click(await screen.findByRole("button", { name: "Save Dev" }));
    expect(screen.getByRole("button", { name: "Remove Dev from saved jobs" })).toHaveAttribute("aria-pressed", "true");
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/jobs/3/saved", expect.objectContaining({ method: "PUT" })),
    );
  });
});

describe("MatchBadge", () => {
  it("shows score and recommendation, or 'Not scored'", async () => {
    renderWithProviders(
      <MatchBadge
        match={{ score: 81, recommendation: "good", effective_recommendation: "strong", overridden: true, coverage: 1, up_to_date: true }}
      />,
    );
    expect(await screen.findByLabelText("Match score 81 out of 100")).toBeInTheDocument();
    expect(screen.getByText(/Strong match/)).toBeInTheDocument();
    expect(screen.getByText("(your rating)")).toBeInTheDocument();
  });

  it("handles unscored jobs", async () => {
    renderWithProviders(<MatchBadge match={null} />);
    expect(await screen.findByText("Not scored")).toBeInTheDocument();
  });
});
