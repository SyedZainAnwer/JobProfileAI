import { z } from "zod";

import { splitLines } from "@/features/profile/profileSchema";
import { splitList } from "@/features/settings/settingsSchema";
import type { AnswersContent, CvContent, CvSection, LetterContent } from "@/types/api";

/** "[Add your salary expectation]" – text the user still has to fill in (same rule as the backend). */
const PLACEHOLDER = /\[[^[\]\n]{3,120}\]/g;

export function findPlaceholders(texts: string[]): string[] {
  const found = new Set<string>();
  for (const text of texts) for (const match of text.matchAll(PLACEHOLDER)) found.add(match[0]);
  return [...found];
}

const line = z.string().trim().max(300, "At most 300 characters");
const requiredLine = (label: string) => z.string().trim().min(1, `${label} is required`).max(300);
const lines = (maxItems: number, label: string) =>
  z
    .string()
    .refine((v) => splitLines(v).length <= maxItems, `At most ${maxItems} ${label}`)
    .refine((v) => splitLines(v).every((item) => item.length <= 600), "Each line can have at most 600 characters");
const list = (maxItems: number) =>
  z.string().refine((v) => splitList(v).length <= maxItems, `At most ${maxItems} items`);

/** "\n\n"-separated paragraphs. */
export function splitParagraphs(value: string): string[] {
  return value
    .split(/\n\s*\n/)
    .map((p) => p.trim())
    .filter(Boolean);
}

// --- CV --------------------------------------------------------------------------------------------------------

export const cvFormSchema = z.object({
  header: z.object({ name: requiredLine("Name"), headline: line, contact: lines(10, "lines") }),
  sections: z
    .array(
      z.object({
        kind: z.enum(["summary", "skills", "experience", "projects", "education", "languages", "custom"]),
        heading: requiredLine("Heading"),
        hasText: z.boolean(),
        text: z.string().max(4000, "At most 4000 characters"),
        groups: z.array(z.object({ label: requiredLine("Label"), items: list(40) })),
        entries: z.array(
          z.object({
            title: requiredLine("Title"),
            subtitle: line,
            meta: line,
            bullets: lines(12, "bullet points"),
            tags: list(30),
          }),
        ),
      }),
    )
    .max(12),
});

export type CvFormValues = z.infer<typeof cvFormSchema>;

export function cvToForm(content: CvContent): CvFormValues {
  return {
    header: {
      name: content.header.name,
      headline: content.header.headline ?? "",
      contact: content.header.contact.join("\n"),
    },
    sections: content.sections.map((s) => ({
      kind: s.kind,
      heading: s.heading,
      hasText: s.text != null,
      text: s.text ?? "",
      groups: s.groups.map((g) => ({ label: g.label, items: g.items.join(", ") })),
      entries: s.entries.map((e) => ({
        title: e.title,
        subtitle: e.subtitle ?? "",
        meta: e.meta ?? "",
        bullets: e.bullets.join("\n"),
        tags: e.tags.join(", "),
      })),
    })),
  };
}

const orNull = (value: string) => (value.trim() ? value.trim() : null);

export function cvFromForm(values: CvFormValues): CvContent {
  return {
    kind: "cv",
    header: {
      name: values.header.name.trim(),
      headline: orNull(values.header.headline),
      contact: splitLines(values.header.contact),
    },
    sections: values.sections.map(
      (s): CvSection => ({
        kind: s.kind,
        heading: s.heading.trim(),
        text: s.hasText ? orNull(s.text) : null,
        groups: s.groups.map((g) => ({ label: g.label.trim(), items: splitList(g.items) })),
        entries: s.entries.map((e) => ({
          title: e.title.trim(),
          subtitle: orNull(e.subtitle),
          meta: orNull(e.meta),
          bullets: splitLines(e.bullets),
          tags: splitList(e.tags),
        })),
      }),
    ),
  };
}

// --- Cover letter ----------------------------------------------------------------------------------------------

export const letterFormSchema = z.object({
  sender: lines(8, "lines"),
  recipient: lines(8, "lines"),
  date: line,
  subject: requiredLine("Subject"),
  salutation: requiredLine("Salutation"),
  body: z
    .string()
    .refine((v) => splitParagraphs(v).length >= 1, "Write at least one paragraph")
    .refine((v) => splitParagraphs(v).length <= 12, "At most 12 paragraphs")
    .refine((v) => splitParagraphs(v).every((p) => p.length <= 4000), "Each paragraph can have at most 4000 characters"),
  closing: requiredLine("Closing"),
  signature: requiredLine("Signature"),
});

export type LetterFormValues = z.infer<typeof letterFormSchema>;

export function letterToForm(content: LetterContent): LetterFormValues {
  return {
    sender: content.sender.join("\n"),
    recipient: content.recipient.join("\n"),
    date: content.date ?? "",
    subject: content.subject,
    salutation: content.salutation,
    body: content.paragraphs.join("\n\n"),
    closing: content.closing,
    signature: content.signature,
  };
}

export function letterFromForm(values: LetterFormValues): LetterContent {
  const plain = (v: string) =>
    v
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
  return {
    kind: "cover_letter",
    sender: plain(values.sender),
    recipient: plain(values.recipient),
    date: orNull(values.date),
    subject: values.subject.trim(),
    salutation: values.salutation.trim(),
    paragraphs: splitParagraphs(values.body),
    closing: values.closing.trim(),
    signature: values.signature.trim(),
  };
}

// --- Answers ---------------------------------------------------------------------------------------------------

export const answersFormSchema = z.object({
  answers: z.array(
    z.object({
      key: z.string(),
      question: z.string(),
      answer: z.string().trim().min(1, "Write an answer or a placeholder").max(4000, "At most 4000 characters"),
    }),
  ),
});

export type AnswersFormValues = z.infer<typeof answersFormSchema>;

export function answersFromForm(values: AnswersFormValues): AnswersContent {
  return { kind: "answers", answers: values.answers.map((a) => ({ ...a, answer: a.answer.trim() })) };
}
