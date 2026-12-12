import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";
import type { ApplicationSummary } from "@/types/api";

import { ApplicationsPage } from "./ApplicationsPage";


afterEach(() => vi.unstubAllGlobals());

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const app = (id: number, company: string, status: ApplicationSummary["status"]): ApplicationSummary => ({
  id,
  job_id: null,
  company,
  job_title: "Frontend Developer",
  status,
  position: 0,
  match_score: id === 1 ? 72 : null,
  applied_on: null,
  follow_up_on: null,
  next_interview_at: null,
  next_reminder:
    id === 2
      ? { id: 5, application_id: 2, kind: "follow_up", title: "Follow up with Beta", due_at: "2020-01-01T09:00:00Z", automatic: true, done_at: null }
      : null,
  overdue_reminders: id === 2 ? 1 : 0,
  updated_at: "2026-12-12T00:00:00Z",
});

function stub(moveStatus = 200) {
  const list = [app(1, "Acme", "interested"), app(2, "Beta", "applied")];
  const fetchMock = vi.fn().mockImplementation((url: string, init?: RequestInit) => {
    if (url.endsWith("/move")) {
      const body = JSON.parse(String(init?.body));
      if (moveStatus !== 200) {
        return Promise.resolve(json({ error: { code: "internal_error", message: "Server error" } }, moveStatus));
      }
      list[0] = { ...list[0]!, ...body };
      return Promise.resolve(json({ data: list[0] }));
    }
    return Promise.resolve(json({ data: list }));
  });
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

describe("ApplicationsPage", () => {
  it("shows a column per status with its cards", async () => {
    stub();
    renderWithProviders(<ApplicationsPage />);
    const interested = await screen.findByRole("region", { name: "Interested" });
    expect(within(interested).getByText("Acme")).toBeInTheDocument();
    expect(within(interested).getByText("72%")).toBeInTheDocument();
    const applied = screen.getByRole("region", { name: "Applied" });
    expect(within(applied).getByText(/Follow up with Beta/)).toBeInTheDocument();
    expect(screen.getAllByRole("region")).toHaveLength(9);
  });

  it("moves a card with the status menu", async () => {
    const fetchMock = stub();
    renderWithProviders(<ApplicationsPage />);
    const interested = await screen.findByRole("region", { name: "Interested" });
    await userEvent.selectOptions(within(interested).getByLabelText(/Move Frontend Developer to/), "technical_interview");

    const technical = screen.getByRole("region", { name: "Technical interview" });
    expect(within(technical).getByText("Acme")).toBeInTheDocument(); // optimistic
    await waitFor(() =>
      expect(fetchMock).toHaveBeenCalledWith("/api/v1/applications/1/move", expect.objectContaining({ method: "POST" })),
    );
  });

  it("rolls back and reports a failed move", async () => {
    stub(500);
    renderWithProviders(<ApplicationsPage />);
    const interested = await screen.findByRole("region", { name: "Interested" });
    await userEvent.selectOptions(within(interested).getByLabelText(/Move Frontend Developer to/), "offer");
    expect(await screen.findByRole("alert")).toHaveTextContent("Could not move the card");
    expect(within(screen.getByRole("region", { name: "Interested" })).getByText("Acme")).toBeInTheDocument();
  });
});
