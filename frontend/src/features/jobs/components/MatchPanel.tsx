import { Link } from "@tanstack/react-router";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  CircleDashed,
  CircleHelp,
  MinusCircle,
  Sparkles,
  UserCircle,
  XCircle,
} from "lucide-react";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Select, Textarea } from "@/components/ui/Field";
import { Skeleton } from "@/components/ui/States";
import { cn } from "@/lib/cn";
import {
  MATCH_STATUS_LABELS,
  RECOMMENDATION_LABELS,
  RECOMMENDATION_TONES,
  formatRelative,
} from "@/lib/format";
import { ApiError, errorMessage } from "@/services/api/client";
import type { MatchCategory, MatchDetail, MatchStatus, Recommendation } from "@/types/api";

import { useAnalyzeJob, useJobMatch, useOverrideRecommendation } from "../queries";

const STATUS_ICON: Record<MatchStatus, typeof CheckCircle2> = {
  confirmed: CheckCircle2,
  partial: CircleDashed,
  missing: CircleHelp,
  mismatch: XCircle,
};

const STATUS_TEXT: Record<MatchStatus, string> = {
  confirmed: "text-success",
  partial: "text-warning",
  missing: "text-muted",
  mismatch: "text-danger",
};

const BAR: Record<MatchStatus, string> = {
  confirmed: "bg-success",
  partial: "bg-warning",
  missing: "bg-line",
  mismatch: "bg-danger",
};

function StatusIcon({ status, className }: { status: MatchStatus; className?: string }) {
  const Icon = STATUS_ICON[status];
  return <Icon aria-label={MATCH_STATUS_LABELS[status]} className={cn("size-4 shrink-0", STATUS_TEXT[status], className)} />;
}

export function CategoryRow({ category }: { category: MatchCategory }) {
  return (
    <details className="group py-3">
      <summary className="flex cursor-pointer list-none items-center gap-3">
        <StatusIcon status={category.status} />
        <span className="min-w-0 flex-1 text-sm font-medium text-fg">
          {category.label} <span className="font-normal text-muted">· {category.weight}%</span>
        </span>
        <span className="hidden w-28 sm:block" aria-hidden>
          <span className="block h-1.5 overflow-hidden rounded-full bg-subtle">
            <span
              className={cn("block h-full rounded-full", BAR[category.status])}
              style={{ width: `${category.score ?? 0}%` }}
            />
          </span>
        </span>
        <span className="w-16 text-right text-sm tabular-nums text-fg">
          {category.score === null ? <span className="text-muted">n/a</span> : `${category.score}/100`}
        </span>
        <ChevronDown aria-hidden className="size-4 text-muted transition-transform group-open:rotate-180" />
      </summary>
      <ul className="mt-2 space-y-1.5 pl-7">
        {category.components.map((component) => (
          <li key={component.key} className="flex gap-2 text-sm">
            <StatusIcon status={component.status} className="mt-0.5 size-3.5" />
            <span className="text-muted">
              <span className="text-fg">{component.label}:</span> {component.detail}
            </span>
          </li>
        ))}
      </ul>
    </details>
  );
}

function SkillChips({ match }: { match: MatchDetail }) {
  const b = match.breakdown;
  if (!b.matching_skills.length && !b.missing_skills.length && !b.missing_optional_skills.length) {
    return <p className="text-sm text-muted">The posting lists no specific technologies.</p>;
  }
  return (
    <div className="space-y-3">
      {b.matching_skills.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-medium tracking-wide text-muted uppercase">Matching skills</h4>
          <div className="flex flex-wrap gap-1.5">
            {b.matching_skills.map((s) => (
              <Badge key={s.skill} tone={s.credit >= 1 ? "success" : "warning"} title={s.required ? "Required" : "Nice to have"}>
                {s.skill}
                {s.via && <span className="opacity-75">(via {s.via})</span>}
                {!s.required && <span className="opacity-75">· plus</span>}
              </Badge>
            ))}
          </div>
        </div>
      )}
      {b.missing_skills.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-medium tracking-wide text-muted uppercase">Missing required skills</h4>
          <div className="flex flex-wrap gap-1.5">
            {b.missing_skills.map((s) => (
              <Badge key={s} tone="danger">
                {s}
              </Badge>
            ))}
          </div>
        </div>
      )}
      {b.missing_optional_skills.length > 0 && (
        <div>
          <h4 className="mb-1.5 text-xs font-medium tracking-wide text-muted uppercase">Nice-to-have you don’t list</h4>
          <div className="flex flex-wrap gap-1.5">
            {b.missing_optional_skills.map((s) => (
              <Badge key={s}>{s}</Badge>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function AiSection({ jobId, match }: { jobId: number; match: MatchDetail }) {
  const analyze = useAnalyzeJob(jobId);
  const explanation = match.ai_explanation;
  const unavailable = analyze.error instanceof ApiError && analyze.error.code === "llm_unavailable";

  return (
    <div className="space-y-3 border-t border-line px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-fg">
          <Sparkles aria-hidden className="size-4 text-accent" /> AI analysis
        </h3>
        <Button
          size="sm"
          variant="secondary"
          loading={analyze.isPending}
          onClick={() => analyze.mutate({ requirements: true, explanation: true })}
        >
          {explanation ? "Analyse again" : "Analyse with local AI"}
        </Button>
      </div>
      {analyze.isPending && (
        <p className="text-sm text-muted" aria-live="polite">
          The local model is reading the posting. This can take a minute on a laptop CPU…
        </p>
      )}
      {analyze.isError && (
        <p role="alert" className="text-sm text-danger">
          {errorMessage(analyze.error)}
          {unavailable && " Start it with `ollama serve`; matching still works without it."}
        </p>
      )}
      {explanation ? (
        <div className="space-y-2 text-sm">
          <p className="text-fg">{explanation.summary}</p>
          {explanation.reasons_to_apply.length > 0 && (
            <ul className="space-y-1">
              {explanation.reasons_to_apply.map((r) => (
                <li key={r} className="flex gap-2 text-muted">
                  <CheckCircle2 aria-hidden className="mt-0.5 size-3.5 shrink-0 text-success" /> {r}
                </li>
              ))}
            </ul>
          )}
          {explanation.reasons_to_hesitate.length > 0 && (
            <ul className="space-y-1">
              {explanation.reasons_to_hesitate.map((r) => (
                <li key={r} className="flex gap-2 text-muted">
                  <MinusCircle aria-hidden className="mt-0.5 size-3.5 shrink-0 text-warning" /> {r}
                </li>
              ))}
            </ul>
          )}
          {explanation.suggested_next_step && <p className="text-muted">Next step: {explanation.suggested_next_step}</p>}
          <p className="text-xs text-muted">
            AI-generated by {explanation.model} {formatRelative(match.ai_explained_at)} from the computed match. It can be
            wrong; the score above is computed without AI.
            {match.ai_explanation_outdated && " The match changed since then – analyse again to refresh it."}
          </p>
        </div>
      ) : (
        !analyze.isPending && (
          <p className="text-sm text-muted">
            Optional: a local LLM (Ollama) re-reads the requirements and explains the match in plain words. Nothing leaves
            your computer.
          </p>
        )
      )}
    </div>
  );
}

const OVERRIDE_OPTIONS: Recommendation[] = ["strong", "good", "possible", "low"];

function OverrideForm({ jobId, match }: { jobId: number; match: MatchDetail }) {
  const override = useOverrideRecommendation(jobId);
  const [value, setValue] = useState<string>(match.override.recommendation ?? "");
  const [note, setNote] = useState(match.override.note ?? "");

  useEffect(() => {
    setValue(match.override.recommendation ?? "");
    setNote(match.override.note ?? "");
  }, [match.override.recommendation, match.override.note]);

  const dirty = value !== (match.override.recommendation ?? "") || note !== (match.override.note ?? "");

  return (
    <form
      className="space-y-3 border-t border-line px-5 py-4"
      onSubmit={(event) => {
        event.preventDefault();
        override.mutate({ recommendation: (value || null) as Recommendation | null, note: note.trim() || null });
      }}
    >
      <h3 className="flex items-center gap-2 text-sm font-semibold text-fg">
        <UserCircle aria-hidden className="size-4 text-muted" /> Your rating
      </h3>
      <Field label="Recommendation">
        {(aria) => (
          <Select {...aria} value={value} onChange={(event) => setValue(event.target.value)}>
            <option value="">Use computed ({RECOMMENDATION_LABELS[match.recommendation]})</option>
            {OVERRIDE_OPTIONS.map((option) => (
              <option key={option} value={option}>
                {RECOMMENDATION_LABELS[option]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field label="Note (optional)">
        {(aria) => (
          <Textarea {...aria} rows={2} maxLength={1000} value={note} onChange={(event) => setNote(event.target.value)} />
        )}
      </Field>
      {override.isError && <p className="text-sm text-danger">{errorMessage(override.error)}</p>}
      <Button type="submit" size="sm" variant="secondary" disabled={!dirty} loading={override.isPending}>
        Save rating
      </Button>
    </form>
  );
}

export function MatchPanel({ jobId }: { jobId: number }) {
  const match = useJobMatch(jobId);

  if (match.isPending) {
    return (
      <Card className="space-y-3 p-5">
        <Skeleton className="h-6 w-1/3" />
        <Skeleton className="h-4 w-2/3" />
        <Skeleton className="h-24 w-full" />
      </Card>
    );
  }
  if (match.isError) {
    const noProfile = match.error instanceof ApiError && match.error.code === "no_profile";
    return (
      <Card className="p-5 text-sm">
        {noProfile ? (
          <p className="text-muted">
            <Link to="/profile" className="font-medium text-accent hover:underline">
              Create your profile
            </Link>{" "}
            to see how well this job matches you.
          </p>
        ) : (
          <p className="text-danger">{errorMessage(match.error)}</p>
        )}
      </Card>
    );
  }

  const data = match.data;
  const b = data.breakdown;
  const tone = RECOMMENDATION_TONES[data.effective_recommendation];

  return (
    <Card>
      <CardHeader title="How well this job matches you" />
      <div className="space-y-4 px-5 py-4">
        <div className="flex flex-wrap items-center gap-4">
          <div className="text-4xl font-semibold tabular-nums text-fg" aria-label={`Score ${data.score} out of 100`}>
            {data.score}
            <span className="text-base font-normal text-muted">/100</span>
          </div>
          <div className="space-y-1">
            <Badge tone={tone}>
              {RECOMMENDATION_LABELS[data.effective_recommendation]}
              {data.override.recommendation && " (your rating)"}
            </Badge>
            <p className="text-xs text-muted">
              Based on {Math.round(data.coverage * 100)}% of the weighted criteria
              {data.analysis?.method === "llm" ? " · requirements read by AI" : " · requirements found by rules"}
              {!data.up_to_date && " · being updated"}
            </p>
          </div>
        </div>
        <p className="text-sm text-fg">{b.summary}</p>
        {b.caps.length > 0 && (
          <ul className="space-y-1 text-xs text-muted">
            {b.caps.map((cap) => (
              <li key={cap}>• {cap}</li>
            ))}
          </ul>
        )}
      </div>

      <div className="divide-y divide-line border-t border-line px-5">
        {b.categories.map((category) => (
          <CategoryRow key={category.key} category={category} />
        ))}
      </div>

      <div className="space-y-4 border-t border-line px-5 py-4">
        <SkillChips match={data} />
        {b.relevant_experience.length > 0 && (
          <div>
            <h4 className="mb-1.5 text-xs font-medium tracking-wide text-muted uppercase">Your most relevant experience</h4>
            <ul className="space-y-1 text-sm text-fg">
              {b.relevant_experience.map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </div>
        )}
        {b.concerns.length > 0 && (
          <div>
            <h4 className="mb-1.5 text-xs font-medium tracking-wide text-muted uppercase">Potential concerns</h4>
            <ul className="space-y-1">
              {b.concerns.map((concern) => (
                <li key={concern} className="flex gap-2 text-sm text-fg">
                  <AlertTriangle aria-hidden className="mt-0.5 size-3.5 shrink-0 text-warning" /> {concern}
                </li>
              ))}
            </ul>
          </div>
        )}
        {b.missing_information.length > 0 && (
          <details className="text-sm">
            <summary className="cursor-pointer text-muted hover:text-fg">
              Not stated in the posting ({b.missing_information.length}) – not counted against you
            </summary>
            <ul className="mt-2 space-y-1 pl-4 text-muted">
              {b.missing_information.map((item) => (
                <li key={item}>• {item}</li>
              ))}
            </ul>
          </details>
        )}
      </div>

      <AiSection jobId={jobId} match={data} />
      <OverrideForm jobId={jobId} match={data} />

      <p className="border-t border-line px-5 py-3 text-xs text-muted">
        The score ranks jobs against your profile. It is not a probability of being hired. Statuses:{" "}
        {(Object.keys(MATCH_STATUS_LABELS) as MatchStatus[]).map((status, i) => (
          <span key={status}>
            {i > 0 && " · "}
            <span className={STATUS_TEXT[status]}>{MATCH_STATUS_LABELS[status]}</span>
          </span>
        ))}
        .
      </p>
    </Card>
  );
}
