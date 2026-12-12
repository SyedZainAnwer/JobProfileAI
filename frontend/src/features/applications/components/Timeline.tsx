import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input, Select } from "@/components/ui/Field";
import { formatDateTime } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import type { ApplicationDetail, ApplicationEventType } from "@/types/api";

import { fromLocalInput } from "../applicationSchema";
import { EVENT_LABELS, MANUAL_EVENTS, STATUS_LABELS } from "../labels";
import { useAddEvent } from "../queries";

const eventSchema = z.object({
  event_type: z.enum(MANUAL_EVENTS as [ApplicationEventType, ...ApplicationEventType[]]),
  note: z.string().trim().max(2000, "At most 2000 characters"),
  occurred_at: z.string().regex(/^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2})?$/),
});
type EventValues = z.infer<typeof eventSchema>;

export function Timeline({ application }: { application: ApplicationDetail }) {
  const add = useAddEvent(application.id);
  const form = useForm<EventValues>({
    resolver: zodResolver(eventSchema),
    defaultValues: { event_type: "note", note: "", occurred_at: "" },
  });
  const submit = form.handleSubmit((values) =>
    add.mutate(
      {
        event_type: values.event_type,
        note: values.note || null,
        ...(values.occurred_at ? { occurred_at: fromLocalInput(values.occurred_at)! } : {}),
      },
      { onSuccess: () => form.reset() },
    ),
  );

  return (
    <Card>
      <CardHeader title="Timeline" description="Recorded automatically, plus what you add." />
      <form noValidate onSubmit={submit} className="space-y-3 border-b border-line px-5 py-4">
        <div className="grid grid-cols-2 gap-2">
          <Field label="Event">
            {(props) => (
              <Select {...props} {...form.register("event_type")}>
                {MANUAL_EVENTS.map((t) => (
                  <option key={t} value={t}>
                    {EVENT_LABELS[t]}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field label="When" hint="Empty = now">
            {(props) => <Input {...props} type="datetime-local" {...form.register("occurred_at")} />}
          </Field>
        </div>
        <Field label="Note" error={form.formState.errors.note?.message}>
          {(props) => <Input {...props} placeholder="e.g. call with the hiring manager" {...form.register("note")} />}
        </Field>
        <div className="flex items-center justify-end gap-2">
          {add.isError && <span className="mr-auto text-sm text-danger">{errorMessage(add.error)}</span>}
          <Button type="submit" size="sm" variant="secondary" loading={add.isPending}>
            Add to timeline
          </Button>
        </div>
      </form>
      <ol className="space-y-3 px-5 py-4">
        {application.events.map((event) => (
          <li key={event.id} className="border-l-2 border-line pl-3">
            <p className="text-sm font-medium text-fg">
              {EVENT_LABELS[event.event_type]}
              {event.event_type === "status_changed" && event.to_status ? `: ${STATUS_LABELS[event.to_status]}` : ""}
            </p>
            {event.note && <p className="text-sm text-muted">{event.note}</p>}
            <p className="text-xs text-muted">
              {formatDateTime(event.occurred_at)}
              {!event.automatic && " · added by you"}
            </p>
          </li>
        ))}
      </ol>
    </Card>
  );
}
