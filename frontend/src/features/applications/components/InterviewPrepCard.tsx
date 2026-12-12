import { MessagesSquare, Sparkles } from "lucide-react";
import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Textarea } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/States";
import { formatDateTime } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { InterviewPrep, PrepCategory, PrepQuestion } from "@/types/api";

import { useBuildInterviewPrep, useInterviewPrep, useSaveInterviewNotes } from "../interviewQueries";

const GROUPS: { title: string; categories: PrepCategory[] }[] = [
  { title: "Introduction and motivation", categories: ["introduction", "motivation"] },
  { title: "Your experience", categories: ["experience"] },
  { title: "Tasks of the role", categories: ["role"] },
  { title: "Technical", categories: ["technical"] },
  { title: "Gaps to prepare", categories: ["gap"] },
  { title: "Behavioural", categories: ["behavioural"] },
];

/** Interview preparation for one application: likely questions, talking points from your profile, your notes. */
export function InterviewPrepCard({ applicationId }: { applicationId: number }) {
  const prep = useInterviewPrep(applicationId);
  const build = useBuildInterviewPrep(applicationId);
  const data = prep.data;

  const actions = (
    <>
      <Button
        size="sm"
        variant="secondary"
        loading={build.isPending && build.variables === false}
        disabled={build.isPending}
        onClick={() => build.mutate(false)}
      >
        {data ? "Rebuild" : "Prepare"}
      </Button>
      <Button
        size="sm"
        variant="ghost"
        loading={build.isPending && build.variables === true}
        disabled={build.isPending}
        onClick={() => build.mutate(true)}
      >
        <Sparkles aria-hidden className="size-4" /> With AI practice answers
      </Button>
    </>
  );

  return (
    <Card>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <MessagesSquare aria-hidden className="size-4 text-muted" /> Interview preparation
          </span>
        }
        description="Likely questions from the job's requirements, with talking points from your profile. Your notes are kept when you rebuild."
        actions={actions}
      />
      <div className="px-5 py-4">
        {build.isError && (
          <p role="alert" className="mb-3 text-sm text-danger">
            {errorMessage(build.error)}
          </p>
        )}
        {prep.isPending ? (
          <Skeleton className="h-16 w-full" />
        ) : !data ? (
          <p className="text-sm text-muted">
            Not prepared yet. “Prepare” works without AI; the AI option also drafts practice answers with your local model.
          </p>
        ) : (
          <PrepBody key={data.generated_at} prep={data} applicationId={applicationId} />
        )}
      </div>
    </Card>
  );
}

function PrepBody({ prep, applicationId }: { prep: InterviewPrep; applicationId: number }) {
  const { content } = prep;
  return (
    <div className="space-y-5">
      <p className="text-xs text-muted">
        Built {formatDateTime(prep.generated_at)}
        {prep.method === "llm" && prep.model ? ` with practice answers from ${prep.model}` : " from rules"}.
        {prep.profile_changed && <span className="text-warning"> Your profile changed since then; rebuild to update.</span>}
      </p>
      {prep.warnings.length > 0 && (
        <details className="text-xs text-muted">
          <summary className="cursor-pointer">{prep.warnings.length} AI sentence(s) removed by the fact check</summary>
          <ul className="mt-1 list-disc space-y-0.5 pl-5">
            {prep.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </details>
      )}
      {content.gaps.length > 0 && (
        <div>
          <h3 className="mb-2 text-sm font-semibold text-fg">Skills the job asks for that your profile does not show</h3>
          <ul className="flex flex-wrap gap-2">
            {content.gaps.map((g) => (
              <li key={g.skill}>
                <Badge tone={g.required ? "warning" : "neutral"} title={g.suggestion}>
                  {g.skill} · {g.required ? "required" : "nice to have"}
                  {g.related ? ` · related: ${g.related}` : ""}
                </Badge>
              </li>
            ))}
          </ul>
        </div>
      )}
      {GROUPS.map((group) => {
        const questions = content.questions.filter((q) => group.categories.includes(q.category));
        if (questions.length === 0) return null;
        return (
          <section key={group.title} aria-label={group.title}>
            <h3 className="mb-2 text-sm font-semibold text-fg">{group.title}</h3>
            <ul className="divide-y divide-line rounded-lg border border-line">
              {questions.map((q) => (
                <QuestionItem key={q.key} question={q} note={prep.notes[q.key] ?? ""} applicationId={applicationId} />
              ))}
            </ul>
          </section>
        );
      })}
      <section aria-label="Questions to ask">
        <h3 className="mb-2 text-sm font-semibold text-fg">Questions you can ask</h3>
        <ul className="list-disc space-y-1 pl-5 text-sm text-fg">
          {content.questions_to_ask.map((q) => (
            <li key={q}>{q}</li>
          ))}
        </ul>
      </section>
      <NoteField applicationId={applicationId} noteKey="general" initial={prep.notes.general ?? ""} label="General notes" />
    </div>
  );
}

function QuestionItem({ question: q, note, applicationId }: { question: PrepQuestion; note: string; applicationId: number }) {
  return (
    <li>
      <details className="group px-4 py-3">
        <summary className="flex cursor-pointer items-start justify-between gap-3 text-sm text-fg">
          {/* Questions may quote a task from the job posting: plain text only. */}
          <span>{q.question}</span>
          {note && <Badge className="shrink-0">Notes</Badge>}
        </summary>
        <div className="mt-3 space-y-3 text-sm">
          <p className="text-xs text-muted">Why: {q.reason}</p>
          {q.talking_points.length > 0 && (
            <ul className="list-disc space-y-1 pl-5 text-fg">
              {q.talking_points.map((p) => (
                <li key={p}>{p}</li>
              ))}
            </ul>
          )}
          {q.sample_answer && (
            <div className="rounded-lg bg-subtle px-3 py-2">
              <p className="mb-1 flex items-center gap-2 text-xs text-muted">
                Practice answer <Badge tone="accent">AI-generated</Badge>
              </p>
              <p className="text-fg">{q.sample_answer}</p>
            </div>
          )}
          <NoteField applicationId={applicationId} noteKey={q.key} initial={note} label="Your notes" />
        </div>
      </details>
    </li>
  );
}

function NoteField({
  applicationId,
  noteKey,
  initial,
  label,
}: {
  applicationId: number;
  noteKey: string;
  initial: string;
  label: string;
}) {
  const save = useSaveInterviewNotes(applicationId);
  const [value, setValue] = useState(initial);
  const [saved, setSaved] = useState(initial);
  const id = `note-${noteKey}`;
  return (
    <div>
      <label htmlFor={id} className="mb-1 block text-xs font-medium text-muted">
        {label}
      </label>
      <Textarea
        id={id}
        rows={2}
        maxLength={5000}
        value={value}
        onChange={(e) => setValue(e.target.value)}
        onBlur={() => {
          if (value.trim() === saved.trim()) return;
          save.mutate({ [noteKey]: value }, { onSuccess: () => setSaved(value) });
        }}
      />
      <p className="mt-1 text-xs text-muted" aria-live="polite">
        {save.isPending ? "Saving…" : save.isError ? errorMessage(save.error) : save.isSuccess ? "Saved" : ""}
      </p>
    </div>
  );
}
