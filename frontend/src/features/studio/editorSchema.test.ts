import { describe, expect, it } from "vitest";

import type { CvContent, LetterContent } from "@/types/api";

import {
  cvFormSchema,
  cvFromForm,
  cvToForm,
  findPlaceholders,
  letterFormSchema,
  letterFromForm,
  letterToForm,
  splitParagraphs,
} from "./editorSchema";

const cv: CvContent = {
  kind: "cv",
  header: { name: "Alex Example", headline: null, contact: ["Ingolstadt", "alex@example.com"] },
  sections: [
    { kind: "summary", heading: "Profile", text: "Student.", groups: [], entries: [] },
    { kind: "skills", heading: "Skills", text: null, groups: [{ label: "Frontend", items: ["React", "Next.js"] }], entries: [] },
    {
      kind: "experience",
      heading: "Experience",
      text: null,
      groups: [],
      entries: [{ title: "Engineer", subtitle: "Example GmbH", meta: null, bullets: ["Built A.", "Built B."], tags: ["React"] }],
    },
  ],
};

describe("CV form model", () => {
  it("round-trips content without changes", () => {
    expect(cvFromForm(cvToForm(cv))).toEqual(cv);
  });

  it("turns lines and comma lists back into arrays", () => {
    const values = cvToForm(cv);
    values.sections[2]!.entries[0]!.bullets = "- Built A.\n\n• Built C.";
    values.sections[1]!.groups[0]!.items = "React, TypeScript,";
    const content = cvFromForm(values);
    expect(content.sections[2]!.entries[0]!.bullets).toEqual(["Built A.", "Built C."]);
    expect(content.sections[1]!.groups[0]!.items).toEqual(["React", "TypeScript"]);
  });

  it("requires a name and entry titles", () => {
    const values = cvToForm(cv);
    values.header.name = " ";
    values.sections[2]!.entries[0]!.title = "";
    const result = cvFormSchema.safeParse(values);
    expect(result.success).toBe(false);
    expect(result.error?.issues.map((i) => i.path.join("."))).toEqual(["header.name", "sections.2.entries.0.title"]);
  });
});

describe("letter form model", () => {
  const letter: LetterContent = {
    kind: "cover_letter",
    sender: ["Alex Example"],
    recipient: ["Acme GmbH", "München"],
    date: "12 December 2026",
    subject: "Application",
    salutation: "Dear Hiring Team,",
    paragraphs: ["First.", "Second [Add why]."],
    closing: "Kind regards,",
    signature: "Alex Example",
  };

  it("edits paragraphs as one text separated by blank lines", () => {
    const values = letterToForm(letter);
    expect(values.body).toBe("First.\n\nSecond [Add why].");
    values.body = "One.\n  \nTwo.\n\n\nThree.";
    expect(letterFromForm(values).paragraphs).toEqual(["One.", "Two.", "Three."]);
    expect(letterFromForm(letterToForm(letter))).toEqual(letter);
  });

  it("needs at least one paragraph", () => {
    expect(letterFormSchema.safeParse({ ...letterToForm(letter), body: "  " }).success).toBe(false);
  });
});

describe("helpers", () => {
  it("finds placeholders like the backend", () => {
    expect(findPlaceholders(["I can start [Add date].", "[x]", "[Add date] again", "[Other one]"])).toEqual([
      "[Add date]",
      "[Other one]",
    ]);
  });

  it("splits paragraphs", () => {
    expect(splitParagraphs("a\n\n b \n\n")).toEqual(["a", "b"]);
  });
});
