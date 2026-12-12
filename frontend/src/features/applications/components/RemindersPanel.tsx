import { zodResolver } from "@hookform/resolvers/zod";
import { Check, RotateCcw, Trash2 } from "lucide-react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input } from "@/components/ui/Field";
import { cn } from "@/lib/cn";
import { formatDateTime, formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { ApplicationDetail, Reminder } from "@/types/api";

import { fromLocalInput } from "../applicationSchema";
import { isOverdue } from "../board";
import { REMINDER_LABELS } from "../labels";
import { useAddReminder, useDeleteReminder, useUpdateReminder } from "../queries";

const reminderSchema = z.object({
  title: z.string().trim().min(1, "What should you be reminded of?").max(300),
  due: z.string().regex(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/, "Pick a date and time"),
});
type ReminderValues = z.infer<typeof reminderSchema>;

export function RemindersPanel({ application }: { application: ApplicationDetail }) {
  const add = useAddReminder(application.id);
  const form = useForm<ReminderValues>({ resolver: zodResolver(reminderSchema), defaultValues: { title: "", due: "" } });
  const open = application.reminders.filter((r) => !r.done_at);
  const done = application.reminders.filter((r) => r.done_at);

  return (
    <Card>
      <CardHeader title="Reminders" description="Shown in JobPilot only; nothing is e-mailed." />
      <div className="px-5 py-3">
        {open.length === 0 ? (
          <p className="py-2 text-sm text-muted">No open reminders.</p>
        ) : (
          <ul className="divide-y divide-line">
            {open.map((r) => (
              <ReminderRow key={r.id} reminder={r} />
            ))}
          </ul>
        )}
        {done.length > 0 && (
          <details className="mt-2 text-sm">
            <summary className="cursor-pointer text-muted">Done ({done.length})</summary>
            <ul className="divide-y divide-line">
              {done.map((r) => (
                <ReminderRow key={r.id} reminder={r} />
              ))}
            </ul>
          </details>
        )}
      </div>
      <form
        noValidate
        onSubmit={form.handleSubmit((v) =>
          add.mutate({ title: v.title, due_at: fromLocalInput(v.due)! }, { onSuccess: () => form.reset() }),
        )}
        className="grid gap-2 border-t border-line px-5 py-4"
      >
        <Field label="New reminder" error={form.formState.errors.title?.message}>
          {(props) => <Input {...props} placeholder="e.g. Send references" {...form.register("title")} />}
        </Field>
        <div className="flex items-end gap-2">
          <Field label="Due" error={form.formState.errors.due?.message} className="flex-1">
            {(props) => <Input {...props} type="datetime-local" {...form.register("due")} />}
          </Field>
          <Button type="submit" variant="secondary" loading={add.isPending}>
            Add
          </Button>
        </div>
        {add.isError && <p className="text-sm text-danger">{errorMessage(add.error)}</p>}
      </form>
    </Card>
  );
}

export function ReminderRow({ reminder: r, context }: { reminder: Reminder; context?: React.ReactNode }) {
  const update = useUpdateReminder();
  const remove = useDeleteReminder();
  const overdue = !r.done_at && isOverdue(r.due_at);
  return (
    <li className="flex items-start gap-2 py-2">
      <div className="min-w-0 flex-1">
        <p className={cn("text-sm", r.done_at ? "text-muted line-through" : "text-fg")}>{r.title}</p>
        {context}
        <p className={cn("text-xs", overdue ? "font-medium text-warning" : "text-muted")} title={formatDateTime(r.due_at) ?? ""}>
          {REMINDER_LABELS[r.kind]} · {overdue ? "due " : ""}
          {formatRelative(r.due_at)}
        </p>
      </div>
      <Button
        size="sm"
        variant="ghost"
        aria-label={r.done_at ? "Mark as not done" : "Mark as done"}
        loading={update.isPending}
        onClick={() => update.mutate({ id: r.id, done: !r.done_at })}
      >
        {!update.isPending && (r.done_at ? <RotateCcw aria-hidden className="size-4" /> : <Check aria-hidden className="size-4" />)}
      </Button>
      {!r.automatic && (
        <Button size="sm" variant="ghost" aria-label="Delete reminder" loading={remove.isPending} onClick={() => remove.mutate(r.id)}>
          {!remove.isPending && <Trash2 aria-hidden className="size-4" />}
        </Button>
      )}
    </li>
  );
}
