import { zodResolver } from "@hookform/resolvers/zod";
import { AlertTriangle, ArrowDown, ArrowUp, CheckCircle2, Download, Info, Trash2 } from "lucide-react";
import type { ReactNode } from "react";
import { useFieldArray, useForm, type FieldPath, type FieldValues, type UseFormReturn } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Field, Input, Textarea } from "@/components/ui/Field";
import { formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import { documentsApi } from "@/services/api/endpoints";
import type { AnswersContent, CvContent, DocumentContent, DocumentDetail, LetterContent } from "@/types/api";

import {
  answersFormSchema,
  answersFromForm,
  cvFormSchema,
  cvFromForm,
  cvToForm,
  letterFormSchema,
  letterFromForm,
  letterToForm,
  type AnswersFormValues,
  type CvFormValues,
  type LetterFormValues,
} from "../editorSchema";
import { DOC_TYPE_LABELS } from "../labels";
import { useSaveVersion, useSetApproval } from "../queries";

interface EditorProps {
  saving: boolean;
  onSave: (content: DocumentContent) => void;
}

export function DocumentEditor({ doc, onSaved }: { doc: DocumentDetail; onSaved: (doc: DocumentDetail) => void }) {
  const save = useSaveVersion();
  const approval = useSetApproval();
  const onSave = (content: DocumentContent) =>
    save.mutate({ id: doc.id, content }, { onSuccess: (created) => onSaved(created) });
  const approved = doc.approved_at != null;
  const blocked = doc.placeholders.length > 0;

  return (
    <Card>
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-5 py-4">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-fg">
            {DOC_TYPE_LABELS[doc.doc_type]} · version {doc.version}
          </h2>
          <p className="mt-0.5 text-sm text-muted">
            {doc.source === "edited" ? "Edited by you" : "Generated"}
            {doc.method === "llm" && doc.model ? ` with ${doc.model}` : " from your profile"} ·{" "}
            {doc.language === "de" ? "German" : "English"} · {formatRelative(doc.created_at)}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <a className={linkButton} href={documentsApi.exportUrl(doc.id, "pdf")} download>
            <Download aria-hidden className="size-4" /> PDF
          </a>
          <a className={linkButton} href={documentsApi.exportUrl(doc.id, "docx")} download>
            <Download aria-hidden className="size-4" /> Word
          </a>
          <Button
            size="sm"
            variant={approved ? "secondary" : "primary"}
            loading={approval.isPending}
            disabled={!approved && blocked}
            title={!approved && blocked ? "Fill in the [placeholders] first" : undefined}
            onClick={() => approval.mutate({ id: doc.id, approved: !approved })}
          >
            {!approval.isPending && <CheckCircle2 aria-hidden className="size-4" />}
            {approved ? "Approved – undo" : "Mark as approved"}
          </Button>
        </div>
      </div>

      <div className="space-y-3 px-5 pt-4">
        <p className="flex items-start gap-2 text-xs text-muted">
          <Info aria-hidden className="mt-0.5 size-3.5 shrink-0" />
          JobPilot never sends anything. Review every line, export the files and submit them yourself. Saving creates a
          new version; earlier versions stay unchanged.
        </p>
        {approval.isError && <Notice tone="danger">{errorMessage(approval.error)}</Notice>}
        {doc.profile_changed && (
          <Notice tone="warning">Your profile changed after this version was created. Generate again to use it.</Notice>
        )}
        {doc.placeholders.length > 0 && (
          <Notice tone="warning">
            Still to fill in: {doc.placeholders.map((p) => <q key={p} className="mr-1 font-medium">{p}</q>)}
          </Notice>
        )}
        {doc.warnings.length > 0 && (
          <details className="rounded-lg border border-line px-3 py-2 text-sm">
            <summary className="cursor-pointer text-fg">Notes from the generator ({doc.warnings.length})</summary>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-muted">
              {doc.warnings.map((w) => (
                <li key={w}>{w}</li>
              ))}
            </ul>
          </details>
        )}
        {save.isError && <Notice tone="danger">{errorMessage(save.error)}</Notice>}
      </div>

      <div className="px-5 py-4">
        {doc.content.kind === "cv" ? (
          <CvEditor key={doc.id} content={doc.content} saving={save.isPending} onSave={onSave} />
        ) : doc.content.kind === "cover_letter" ? (
          <LetterEditor key={doc.id} content={doc.content} saving={save.isPending} onSave={onSave} />
        ) : (
          <AnswersEditor key={doc.id} content={doc.content} saving={save.isPending} onSave={onSave} />
        )}
      </div>
    </Card>
  );
}

const linkButton =
  "inline-flex h-8 items-center gap-1.5 rounded-lg border border-line bg-panel px-3 text-sm font-medium text-fg hover:bg-subtle";

function Notice({ tone, children }: { tone: "warning" | "danger"; children: ReactNode }) {
  return (
    <div
      role={tone === "danger" ? "alert" : undefined}
      className={
        tone === "danger"
          ? "flex gap-2 rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger"
          : "flex gap-2 rounded-lg bg-warning-soft px-3 py-2 text-sm text-warning"
      }
    >
      <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" />
      <div>{children}</div>
    </div>
  );
}

function SaveBar({ dirty, saving, onReset }: { dirty: boolean; saving: boolean; onReset: () => void }) {
  return (
    <div className="sticky bottom-0 -mx-5 mt-6 flex items-center justify-end gap-2 border-t border-line bg-panel px-5 py-3">
      {dirty && <span className="mr-auto text-sm text-muted">Unsaved changes</span>}
      <Button variant="ghost" disabled={!dirty || saving} onClick={onReset}>
        Discard
      </Button>
      <Button type="submit" disabled={!dirty} loading={saving}>
        Save as new version
      </Button>
    </div>
  );
}

// --- Generic fields bound to react-hook-form ------------------------------------------------------------------

function TextInput<T extends FieldValues>({
  form,
  name,
  label,
  hint,
  className,
}: {
  form: UseFormReturn<T>;
  name: FieldPath<T>;
  label: string;
  hint?: ReactNode;
  className?: string;
}) {
  const error = form.getFieldState(name, form.formState).error?.message;
  return (
    <Field label={label} hint={hint} error={error} className={className}>
      {(props) => <Input {...props} {...form.register(name)} />}
    </Field>
  );
}

function TextArea<T extends FieldValues>({
  form,
  name,
  label,
  hint,
  rows = 3,
  className,
}: {
  form: UseFormReturn<T>;
  name: FieldPath<T>;
  label: string;
  hint?: ReactNode;
  rows?: number;
  className?: string;
}) {
  const error = form.getFieldState(name, form.formState).error?.message;
  return (
    <Field label={label} hint={hint} error={error} className={className}>
      {(props) => <Textarea {...props} rows={rows} {...form.register(name)} />}
    </Field>
  );
}

// --- CV -------------------------------------------------------------------------------------------------------

function CvEditor({ content, saving, onSave }: EditorProps & { content: CvContent }) {
  const defaults = cvToForm(content);
  const form = useForm<CvFormValues>({ resolver: zodResolver(cvFormSchema), defaultValues: defaults });
  const sections = useFieldArray({ control: form.control, name: "sections" });

  return (
    <form noValidate onSubmit={form.handleSubmit((values) => onSave(cvFromForm(values)))}>
      <div className="grid gap-4 md:grid-cols-2">
        <TextInput form={form} name="header.name" label="Name" />
        <TextInput form={form} name="header.headline" label="Headline" />
        <TextArea form={form} name="header.contact" label="Contact lines" hint="One per line." className="md:col-span-2" rows={2} />
      </div>
      <div className="mt-6 space-y-4">
        {sections.fields.map((section, index) => (
          <fieldset key={section.id} className="rounded-lg border border-line p-4">
            <div className="mb-3 flex items-end gap-2">
              <TextInput form={form} name={`sections.${index}.heading`} label="Section heading" className="flex-1" />
              <Button
                variant="ghost"
                size="sm"
                aria-label="Move section up"
                disabled={index === 0}
                onClick={() => sections.move(index, index - 1)}
              >
                <ArrowUp aria-hidden className="size-4" />
              </Button>
              <Button
                variant="ghost"
                size="sm"
                aria-label="Move section down"
                disabled={index === sections.fields.length - 1}
                onClick={() => sections.move(index, index + 1)}
              >
                <ArrowDown aria-hidden className="size-4" />
              </Button>
              <Button variant="ghost" size="sm" aria-label="Remove section" onClick={() => sections.remove(index)}>
                <Trash2 aria-hidden className="size-4" />
              </Button>
            </div>
            <SectionBody form={form} index={index} />
          </fieldset>
        ))}
      </div>
      <SaveBar dirty={form.formState.isDirty} saving={saving} onReset={() => form.reset(defaults)} />
    </form>
  );
}

function SectionBody({ form, index }: { form: UseFormReturn<CvFormValues>; index: number }) {
  const entries = useFieldArray({ control: form.control, name: `sections.${index}.entries` });
  const groups = useFieldArray({ control: form.control, name: `sections.${index}.groups` });
  const hasText = form.watch(`sections.${index}.hasText`);

  return (
    <div className="space-y-3">
      {hasText && <TextArea form={form} name={`sections.${index}.text`} label="Text" rows={4} />}
      {groups.fields.map((group, g) => (
        <div key={group.id} className="grid items-end gap-2 md:grid-cols-[200px_1fr_auto]">
          <TextInput form={form} name={`sections.${index}.groups.${g}.label`} label="Group" />
          <TextInput form={form} name={`sections.${index}.groups.${g}.items`} label="Items" hint="Comma separated." />
          <Button variant="ghost" size="sm" aria-label="Remove group" onClick={() => groups.remove(g)}>
            <Trash2 aria-hidden className="size-4" />
          </Button>
        </div>
      ))}
      {entries.fields.map((entry, e) => (
        <div key={entry.id} className="rounded-lg bg-subtle p-3">
          <div className="grid gap-3 md:grid-cols-3">
            <TextInput form={form} name={`sections.${index}.entries.${e}.title`} label="Title" />
            <TextInput form={form} name={`sections.${index}.entries.${e}.subtitle`} label="Organisation" />
            <TextInput form={form} name={`sections.${index}.entries.${e}.meta`} label="Dates · place" />
          </div>
          <TextArea
            form={form}
            name={`sections.${index}.entries.${e}.bullets`}
            label="Bullet points"
            hint="One per line. Remove what is not relevant for this job."
            rows={4}
            className="mt-3"
          />
          <div className="mt-3 flex items-end gap-2">
            <TextInput
              form={form}
              name={`sections.${index}.entries.${e}.tags`}
              label="Technologies"
              hint="Comma separated."
              className="flex-1"
            />
            <Button variant="ghost" size="sm" onClick={() => entries.remove(e)}>
              <Trash2 aria-hidden className="size-4" /> Remove entry
            </Button>
          </div>
        </div>
      ))}
    </div>
  );
}

// --- Cover letter ---------------------------------------------------------------------------------------------

function LetterEditor({ content, saving, onSave }: EditorProps & { content: LetterContent }) {
  const defaults = letterToForm(content);
  const form = useForm<LetterFormValues>({ resolver: zodResolver(letterFormSchema), defaultValues: defaults });
  return (
    <form noValidate onSubmit={form.handleSubmit((values) => onSave(letterFromForm(values)))}>
      <div className="grid gap-4 md:grid-cols-2">
        <TextArea form={form} name="sender" label="Sender" hint="One line each." rows={3} />
        <TextArea form={form} name="recipient" label="Recipient" hint="One line each." rows={3} />
        <TextInput form={form} name="date" label="Place and date" />
        <TextInput form={form} name="subject" label="Subject" />
        <TextInput form={form} name="salutation" label="Salutation" className="md:col-span-2" />
        <TextArea
          form={form}
          name="body"
          label="Letter"
          hint="Separate paragraphs with an empty line. Replace every [placeholder] with your own words."
          rows={16}
          className="md:col-span-2"
        />
        <TextInput form={form} name="closing" label="Closing" />
        <TextInput form={form} name="signature" label="Signature" />
      </div>
      <SaveBar dirty={form.formState.isDirty} saving={saving} onReset={() => form.reset(defaults)} />
    </form>
  );
}

// --- Answers --------------------------------------------------------------------------------------------------

function AnswersEditor({ content, saving, onSave }: EditorProps & { content: AnswersContent }) {
  const defaults: AnswersFormValues = { answers: content.answers };
  const form = useForm<AnswersFormValues>({ resolver: zodResolver(answersFormSchema), defaultValues: defaults });
  return (
    <form noValidate onSubmit={form.handleSubmit((values) => onSave(answersFromForm(values)))}>
      <div className="space-y-4">
        {content.answers.map((answer, index) => (
          <TextArea key={answer.key} form={form} name={`answers.${index}.answer`} label={answer.question} rows={4} />
        ))}
      </div>
      <SaveBar dirty={form.formState.isDirty} saving={saving} onReset={() => form.reset(defaults)} />
    </form>
  );
}

