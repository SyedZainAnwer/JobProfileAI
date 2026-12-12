import { zodResolver } from "@hookform/resolvers/zod";
import { Link, getRouteApi, useNavigate } from "@tanstack/react-router";
import { ArrowLeft, ExternalLink, FileText, Trash2 } from "lucide-react";
import { useForm, type FieldPath } from "react-hook-form";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { ErrorState, Skeleton } from "@/components/ui/States";
import { useJobDocuments } from "@/features/studio/queries";
import { formatDate } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { ApplicationDetail, ApplicationStatus, DocumentType } from "@/types/api";

import {
  applicationFormSchema,
  fromFormValues,
  toFormValues,
  type ApplicationFormValues,
} from "./applicationSchema";
import { InterviewPrepCard } from "./components/InterviewPrepCard";
import { RemindersPanel } from "./components/RemindersPanel";
import { Timeline } from "./components/Timeline";
import { STATUS_LABELS, STATUS_TONES, STATUSES } from "./labels";
import { useApplication, useDeleteApplication, useUpdateApplication } from "./queries";

const route = getRouteApi("/applications/$applicationId");

export function ApplicationDetailPage() {
  const { applicationId } = route.useParams();
  const id = Number(applicationId);
  const application = useApplication(id);

  return (
    <>
      <Link to="/applications" className="mb-4 inline-flex items-center gap-1.5 text-sm text-muted hover:text-fg">
        <ArrowLeft aria-hidden className="size-4" /> All applications
      </Link>
      {application.isPending ? (
        <Skeleton className="h-96 w-full" />
      ) : application.isError ? (
        <Card>
          <ErrorState error={application.error} onRetry={() => application.refetch()} />
        </Card>
      ) : (
        <Detail application={application.data} />
      )}
    </>
  );
}

function Detail({ application: a }: { application: ApplicationDetail }) {
  const update = useUpdateApplication(a.id);
  const remove = useDeleteApplication();
  const navigate = useNavigate();

  const onDelete = () => {
    if (!window.confirm(`Delete the application for ${a.job_title} at ${a.company}? Its timeline and reminders are deleted too.`))
      return;
    remove.mutate(a.id, { onSuccess: () => void navigate({ to: "/applications" }) });
  };

  return (
    <>
      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0">
          <h1 className="text-2xl font-semibold tracking-tight text-fg">{a.job_title}</h1>
          <p className="mt-1 flex flex-wrap items-center gap-2 text-sm text-muted">
            {a.company}
            <Badge tone={STATUS_TONES[a.status]}>{STATUS_LABELS[a.status]}</Badge>
            {a.match_score != null && <span>Match {a.match_score}%</span>}
            {a.job_active === false && <Badge tone="warning">Listing no longer active</Badge>}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <label className="text-sm">
            <span className="sr-only">Status</span>
            <Select
              value={a.status}
              disabled={update.isPending}
              onChange={(e) => update.mutate({ status: e.target.value as ApplicationStatus })}
              className="w-52"
            >
              {STATUSES.map((s) => (
                <option key={s} value={s}>
                  {STATUS_LABELS[s]}
                </option>
              ))}
            </Select>
          </label>
          {a.job_id != null && (
            <Link to="/studio" search={{ jobId: a.job_id }} className={linkButton}>
              <FileText aria-hidden className="size-4" /> Studio
            </Link>
          )}
          {a.job_id != null && (
            <Link to="/jobs/$jobId" params={{ jobId: String(a.job_id) }} className={linkButton}>
              Job
            </Link>
          )}
          {a.job_url && (
            <a href={a.job_url} target="_blank" rel="noopener noreferrer" className={linkButton}>
              Original listing <ExternalLink aria-hidden className="size-4" />
            </a>
          )}
          <Button variant="ghost" aria-label="Delete application" loading={remove.isPending} onClick={onDelete}>
            {!remove.isPending && <Trash2 aria-hidden className="size-4" />}
          </Button>
        </div>
      </div>
      {update.isError && (
        <p role="alert" className="mb-4 text-sm text-danger">
          {errorMessage(update.error)}
        </p>
      )}

      <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_380px]">
        <div className="space-y-4">
          <DetailsForm key={a.updated_at} application={a} />
          <InterviewPrepCard applicationId={a.id} />
          {a.description_snapshot && (
            <Card>
              <details className="px-5 py-4">
                <summary className="cursor-pointer text-sm font-semibold text-fg">
                  Job description (saved when you started tracking)
                </summary>
                {/* Untrusted text: rendered as plain text only. */}
                <p className="mt-3 max-h-[32rem] overflow-y-auto whitespace-pre-wrap text-sm text-muted">
                  {a.description_snapshot}
                </p>
              </details>
            </Card>
          )}
        </div>
        <div className="space-y-4">
          <RemindersPanel application={a} />
          <Timeline application={a} />
        </div>
      </div>
    </>
  );
}

const linkButton =
  "inline-flex h-10 items-center gap-2 rounded-lg border border-line bg-panel px-4 text-sm font-medium text-fg hover:bg-subtle";

function DetailsForm({ application: a }: { application: ApplicationDetail }) {
  const update = useUpdateApplication(a.id);
  const documents = useJobDocuments(a.job_id ?? undefined);
  const defaults = toFormValues(a);
  const form = useForm<ApplicationFormValues>({ resolver: zodResolver(applicationFormSchema), defaultValues: defaults });

  const text = (name: FieldPath<ApplicationFormValues>, label: string, props: Record<string, unknown> = {}) => (
    <Field label={label} error={form.formState.errors[name]?.message}>
      {(field) => <Input {...field} {...props} {...form.register(name)} />}
    </Field>
  );
  const area = (name: FieldPath<ApplicationFormValues>, label: string, className?: string) => (
    <Field label={label} error={form.formState.errors[name]?.message} className={className}>
      {(field) => <Textarea {...field} rows={3} {...form.register(name)} />}
    </Field>
  );
  const docSelect = (name: "cv_document_id" | "cover_letter_document_id", type: DocumentType, label: string) => {
    const options = (documents.data ?? []).filter((d) => d.doc_type === type);
    return (
      <Field
        label={label}
        hint={a.job_id == null ? "Only for jobs tracked from JobPilot." : options.length ? undefined : "Generate one in the Studio first."}
      >
        {(field) => (
          <Select {...field} disabled={a.job_id == null} {...form.register(name)}>
            <option value="">None</option>
            {options.map((d) => (
              <option key={d.id} value={d.id}>
                Version {d.version} ({d.language.toUpperCase()}, {formatDate(d.created_at)}){d.approved_at ? " ✓ approved" : ""}
              </option>
            ))}
          </Select>
        )}
      </Field>
    );
  };

  return (
    <Card>
      <CardHeader title="Details" description="Only what you enter. Recruiter details stay on this machine." />
      <form noValidate onSubmit={form.handleSubmit((values) => update.mutate(fromFormValues(values)))}>
        <div className="grid gap-4 px-5 py-4 md:grid-cols-2">
          {text("company", "Company")}
          {text("job_title", "Job title")}
          {text("job_url", "Job link", { type: "url", placeholder: "https://" })}
          {text("applied_on", "Applied on", { type: "date" })}
          {docSelect("cv_document_id", "cv", "CV version sent")}
          {docSelect("cover_letter_document_id", "cover_letter", "Cover letter version sent")}
          {text("follow_up_on", "Follow up on", { type: "date" })}
          {text("next_interview_at", "Next interview", { type: "datetime-local" })}
          {text("recruiter_name", "Recruiter")}
          {text("recruiter_email", "Recruiter e-mail", { type: "email" })}
          {text("recruiter_phone", "Recruiter phone", { type: "tel" })}
          <div className="grid grid-cols-[1fr_96px] gap-2">
            {text("salary_offered", "Salary offered (yearly)", { inputMode: "numeric" })}
            {text("salary_currency", "Currency")}
          </div>
          {area("interview_notes", "Interview notes", "md:col-span-2")}
          {area("notes", "Notes", "md:col-span-2")}
        </div>
        <div className="flex items-center justify-end gap-2 border-t border-line px-5 py-3">
          {update.isError && <span className="mr-auto text-sm text-danger">{errorMessage(update.error)}</span>}
          <Button variant="ghost" disabled={!form.formState.isDirty} onClick={() => form.reset(defaults)}>
            Discard
          </Button>
          <Button type="submit" disabled={!form.formState.isDirty} loading={update.isPending}>
            Save
          </Button>
        </div>
      </form>
    </Card>
  );
}
