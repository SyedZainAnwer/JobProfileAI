import { zodResolver } from "@hookform/resolvers/zod";
import { useEffect } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input } from "@/components/ui/Field";
import { ErrorState, Skeleton } from "@/components/ui/States";
import { useReminderSettings, useSaveReminderSettings } from "@/features/applications/queries";
import { errorMessage } from "@/services/api/client";
import type { ReminderSettings } from "@/types/api";

const int = (min: number, max: number) =>
  z.coerce.number({ error: "Enter a number" }).int("Whole number").min(min, `At least ${min}`).max(max, `At most ${max}`);

export const reminderSettingsSchema = z
  .object({
    follow_up_days: int(1, 60),
    review_after_days: int(1, 120),
    interview_hours_before: int(1, 168),
    hour_of_day: int(0, 23),
    timezone: z.string().trim().min(1, "Time zone is required").max(64),
  })
  .refine((v) => v.review_after_days > v.follow_up_days, {
    path: ["review_after_days"],
    message: "Must be later than the follow-up",
  });

type FormInput = z.input<typeof reminderSettingsSchema>;

function ReminderForm({ settings }: { settings: ReminderSettings }) {
  const save = useSaveReminderSettings();
  const form = useForm<FormInput, unknown, ReminderSettings>({
    resolver: zodResolver(reminderSettingsSchema),
    defaultValues: settings,
  });
  useEffect(() => form.reset(settings), [settings, form]);
  const field = (name: keyof FormInput, label: string, hint?: string) => (
    <Field label={label} hint={hint} error={form.formState.errors[name]?.message}>
      {(props) => <Input {...props} inputMode={name === "timezone" ? undefined : "numeric"} {...form.register(name)} />}
    </Field>
  );

  return (
    <form noValidate onSubmit={form.handleSubmit((values) => save.mutate(values))}>
      <div className="grid gap-4 px-5 py-5 md:grid-cols-3">
        {field("follow_up_days", "Follow up after (days)", "After you apply.")}
        {field("review_after_days", "Review unanswered after (days)")}
        {field("interview_hours_before", "Interview reminder (hours before)")}
        {field("hour_of_day", "Time of day (0–23)", "For date-based reminders.")}
        {field("timezone", "Time zone", "IANA name, e.g. Europe/Berlin.")}
      </div>
      <div className="flex items-center justify-end gap-3 border-t border-line px-5 py-3">
        {save.isError && <span className="mr-auto text-sm text-danger">{errorMessage(save.error)}</span>}
        {save.isSuccess && !form.formState.isDirty && <span className="mr-auto text-sm text-muted">Saved.</span>}
        <Button type="submit" disabled={!form.formState.isDirty} loading={save.isPending}>
          Save reminders
        </Button>
      </div>
    </form>
  );
}

export function ReminderSettingsCard() {
  const settings = useReminderSettings();
  return (
    <Card>
      <CardHeader
        title="Reminders"
        description="Automatic follow-up, review and interview reminders. Shown in the app only; no e-mails are sent."
      />
      {settings.isPending ? (
        <div className="p-5">
          <Skeleton className="h-16 w-full" />
        </div>
      ) : settings.isError ? (
        <ErrorState error={settings.error} onRetry={() => settings.refetch()} />
      ) : (
        <ReminderForm settings={settings.data} />
      )}
    </Card>
  );
}
