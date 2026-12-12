import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";
import type { DocumentDetail } from "@/types/api";

import { DocumentEditor } from "./DocumentEditor";

afterEach(() => vi.unstubAllGlobals());

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const letter: DocumentDetail = {
  id: 7,
  job_id: 3,
  doc_type: "cover_letter",
  version: 1,
  language: "en",
  template: null,
  source: "generated",
  method: "rules",
  model: null,
  parent_id: null,
  created_at: new Date().toISOString(),
  approved_at: null,
  job: { id: 3, title: "Frontend Developer", company_name: "Acme Example GmbH" },
  content: {
    kind: "cover_letter",
    sender: ["Alex Example"],
    recipient: ["Acme Example GmbH"],
    date: "12 December 2026",
    subject: "Application for the position of Frontend Developer",
    salutation: "Dear Hiring Team,",
    paragraphs: ["I am applying.", "[Add why Acme Example GmbH interests you.]"],
    closing: "Kind regards,",
    signature: "Alex Example",
  },
  warnings: ["Not claimed because your profile does not show them: Kotlin."],
  placeholders: ["[Add why Acme Example GmbH interests you.]"],
  exported: [],
  profile_changed: false,
};

describe("DocumentEditor", () => {
  it("blocks approval while placeholders are open and offers exports", async () => {
    renderWithProviders(<DocumentEditor doc={letter} onSaved={() => {}} />);
    expect(await screen.findByText("Cover letter · version 1")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /mark as approved/i })).toBeDisabled();
    expect(screen.getByText(/Still to fill in/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /pdf/i })).toHaveAttribute("href", "/api/v1/documents/7/export?format=pdf");
    expect(screen.getByRole("link", { name: /word/i })).toHaveAttribute("href", "/api/v1/documents/7/export?format=docx");
    expect(screen.getByRole("button", { name: /save as new version/i })).toBeDisabled();
  });

  it("saves an edit as a new version", async () => {
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
      const body = JSON.parse(String(init?.body));
      return Promise.resolve(
        json({ data: { ...letter, id: 8, version: 2, source: "edited", parent_id: 7, content: body.content, placeholders: [] } }, 201),
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    const onSaved = vi.fn();
    renderWithProviders(<DocumentEditor doc={letter} onSaved={onSaved} />);

    const body = await screen.findByLabelText("Letter");
    await userEvent.clear(body);
    await userEvent.type(body, "I am applying.{enter}{enter}I use your booking app every week.");
    await userEvent.click(screen.getByRole("button", { name: /save as new version/i }));

    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(url).toBe("/api/v1/documents/7/versions");
    expect(JSON.parse(String(init.body)).content.paragraphs).toEqual([
      "I am applying.",
      "I use your booking app every week.",
    ]);
    expect(onSaved.mock.calls[0]![0].version).toBe(2);
  });
});
