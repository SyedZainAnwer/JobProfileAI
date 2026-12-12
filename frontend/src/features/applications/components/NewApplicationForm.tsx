import { zodResolver } from "@hookform/resolvers/zod";
import { useNavigate } from "@tanstack/react-router";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { Field, Input, Select } from "@/components/ui/Field";
import { errorMessage } from "@/services/api/client";

import { newApplicationSchema, type NewApplicationValues } from "../applicationSchema";
import { STATUS_LABELS, STATUSES } from "../labels";
import { useCreateApplication } from "../queries";

/** Track an application for a job that is not in JobPilot (e.g. found elsewhere). */
export function NewApplicationForm({ onDone }: { onDone: () => void }) {
  const create = useCreateApplication();
  const navigate = useNavigate();
  const form = useForm<NewApplicationValues>({
    resolver: zodResolver(newApplicationSchema),
    defaultValues: { company: "", job_title: "", job_url: "", status: "interested" },
  });
  const error = (name: keyof NewApplicationValues) => form.formState.errors[name]?.message;

  const submit = form.handleSubmit((values) =>
    create.mutate(
      { company: values.company, job_title: values.job_title, job_url: values.job_url || null, status: values.status },
      {
        onSuccess: (created) => {
          onDone();
          void navigate({ to: "/applications/$applicationId", params: { applicationId: String(created.id) } });
        },
      },
    ),
  );

  return (
    <form noValidate onSubmit={submit} className="grid gap-3 px-5 py-4 md:grid-cols-[1fr_1fr_1fr_200px_auto] md:items-end">
      <Field label="Company" error={error("company")}>
        {(props) => <Input {...props} {...form.register("company")} />}
      </Field>
      <Field label="Job title" error={error("job_title")}>
        {(props) => <Input {...props} {...form.register("job_title")} />}
      </Field>
      <Field label="Job link" error={error("job_url")}>
        {(props) => <Input {...props} type="url" placeholder="https://" {...form.register("job_url")} />}
      </Field>
      <Field label="Status">
        {(props) => (
          <Select {...props} {...form.register("status")}>
            {STATUSES.map((s) => (
              <option key={s} value={s}>
                {STATUS_LABELS[s]}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Button type="submit" loading={create.isPending}>
        Add
      </Button>
      {create.isError && (
        <p role="alert" className="text-sm text-danger md:col-span-5">
          {errorMessage(create.error)}
        </p>
      )}
    </form>
  );
}
