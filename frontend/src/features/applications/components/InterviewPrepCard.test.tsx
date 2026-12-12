import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { renderWithProviders } from "@/test/utils";
import type { InterviewPrep } from "@/types/api";

import { InterviewPrepCard } from "./InterviewPrepCard";

afterEach(() => vi.unstubAllGlobals());

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

const prep: InterviewPrep = {
  application_id: 7,
  content: {
    job_title: "Full Stack Developer",
    company: "Example GmbH",
    questions: [
      {
        key: "intro",
        category: "introduction",
        question: "Tell us about yourself.",
        reason: "Almost every interview starts here.",
        talking_points: ["Currently Working Student at Example Labs."],
        sample_answer: "I build web applications with React.",
      },
      {
        key: "gap:GraphQL",
        category: "gap",
        question: "The role asks for GraphQL. What is your experience with it?",
        reason: "GraphQL is required.",
        talking_points: ["Your profile does not show GraphQL."],
        sample_answer: null,
      },
    ],
    gaps: [{ skill: "GraphQL", required: true, related: null, suggestion: "Say so honestly." }],
    questions_to_ask: ["How do you review, test and release code?"],
  },
  notes: {},
  warnings: [],
  method: "llm",
  model: "qwen3:8b",
  generated_at: "2026-12-12T10:00:00Z",
  profile_changed: true,
};

describe("InterviewPrepCard", () => {
  it("builds on request", async () => {
    const fetchMock = vi
      .fn()
      .mockImplementation((_url: string, init?: RequestInit) =>
        Promise.resolve(json({ data: init?.method === "POST" ? prep : null })),
      );
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<InterviewPrepCard applicationId={7} />);
    expect(await screen.findByText(/Not prepared yet/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Prepare" }));
    expect(await screen.findByText("Tell us about yourself.")).toBeInTheDocument();
    const post = fetchMock.mock.calls.find(([, init]) => init?.method === "POST")!;
    expect(String(post[0])).toContain("/applications/7/interview-prep");
    expect(JSON.parse(String(post[1].body))).toEqual({ use_ai: false });
  });

  it("shows groups, gaps, AI label and saves notes on blur", async () => {
    const fetchMock = vi.fn().mockImplementation((_url: string, init?: RequestInit) => {
      if (init?.method === "PATCH") {
        const { notes } = JSON.parse(String(init.body));
        return Promise.resolve(json({ data: { ...prep, notes } }));
      }
      return Promise.resolve(json({ data: prep }));
    });
    vi.stubGlobal("fetch", fetchMock);
    renderWithProviders(<InterviewPrepCard applicationId={7} />);

    expect(await screen.findByRole("region", { name: "Gaps to prepare" })).toBeInTheDocument();
    expect(screen.getByText(/GraphQL · required/)).toBeInTheDocument();
    expect(screen.getByText(/Your profile changed since then/)).toBeInTheDocument();
    expect(screen.getByText("AI-generated")).toBeInTheDocument();
    expect(screen.getByText("How do you review, test and release code?")).toBeInTheDocument();

    const general = screen.getByLabelText("General notes");
    await userEvent.type(general, "Bring my ID");
    await userEvent.tab();
    await waitFor(() => expect(fetchMock.mock.calls.some(([, init]) => init?.method === "PATCH")).toBe(true));
    const patch = fetchMock.mock.calls.find(([, init]) => init?.method === "PATCH")!;
    expect(String(patch[0])).toContain("/interview-prep/notes");
    expect(JSON.parse(String(patch[1].body))).toEqual({ notes: { general: "Bring my ID" } });
  });
});
