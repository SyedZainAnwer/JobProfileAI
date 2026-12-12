import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";

import { PageHeader } from "@/components/layout/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input, Select, Textarea } from "@/components/ui/Field";
import { ErrorState, Skeleton } from "@/components/ui/States";
import { formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import { settingsApi } from "@/services/api/endpoints";
import { useThemeStore, type Theme } from "@/stores/themeStore";
import type { CollectionSettings, JobSource } from "@/types/api";

import { MatchingSettingsCard } from "./MatchingSettingsCard";
import { ReminderSettingsCard } from "./ReminderSettingsCard";
import {
  BOARD_TOKEN_PATTERN,
  collectionFormSchema,
  fromFormValues,
  splitList,
  toFormValues,
  type CollectionFormInput,
  type CollectionFormValues,
} from "./settingsSchema";

const keys = { collection: ["settings", "collection"] as const, sources: ["settings", "sources"] as const };

function CollectionSettingsForm({ settings }: { settings: CollectionSettings }) {
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: settingsApi.putCollection,
    onSuccess: (data) => queryClient.setQueryData(keys.collection, data),
  });
  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isDirty },
  } = useForm<CollectionFormInput, unknown, CollectionFormValues>({
    resolver: zodResolver(collectionFormSchema),
    defaultValues: toFormValues(settings),
  });

  useEffect(() => reset(toFormValues(settings)), [settings, reset]);

  return (
    <form noValidate onSubmit={handleSubmit((values) => save.mutate(fromFormValues(values)))}>
      <div className="grid gap-5 px-5 py-5 md:grid-cols-2">
        <label className="flex items-center gap-3 text-sm font-medium text-fg md:col-span-2">
          <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register("auto_sync_enabled")} />
          Collect jobs automatically
        </label>
        <Field label="Collection interval (hours)" error={errors.interval_hours?.message} hint="Daily (24) is usually enough.">
          {(aria) => <Input type="number" min={1} max={168} {...aria} {...register("interval_hours")} />}
        </Field>
        <Field
          label="Mark jobs inactive after (days)"
          error={errors.inactive_after_days?.message}
          hint="Jobs not seen in collections for this long are hidden, never deleted."
        >
          {(aria) => <Input type="number" min={3} max={90} {...aria} {...register("inactive_after_days")} />}
        </Field>
        <Field
          label="Target role keywords"
          className="md:col-span-2"
          error={errors.target_keywords?.message}
          hint="A job is kept when its title contains at least one keyword. Comma separated."
        >
          {(aria) => <Textarea rows={2} {...aria} {...register("target_keywords")} />}
        </Field>
        <Field
          label="Excluded title keywords"
          className="md:col-span-2"
          error={errors.exclude_keywords?.message}
          hint="Jobs whose title contains any of these are skipped (e.g. sales, mechanical)."
        >
          {(aria) => <Textarea rows={2} {...aria} {...register("exclude_keywords")} />}
        </Field>
        <Field label="Countries" error={errors.countries?.message} hint="ISO codes, e.g. DE, AT, CH.">
          {(aria) => <Input {...aria} {...register("countries")} />}
        </Field>
        <label className="flex items-center gap-3 self-end pb-2 text-sm text-fg">
          <input type="checkbox" className="size-4 accent-[var(--accent)]" {...register("include_unknown_country")} />
          Keep jobs whose country is unknown (e.g. “Remote”)
        </label>
      </div>
      <div className="flex items-center justify-end gap-3 border-t border-line px-5 py-3">
        {save.isError && <span className="text-sm text-danger">{errorMessage(save.error)}</span>}
        {save.isSuccess && !isDirty && <span className="text-sm text-success">Saved</span>}
        <Button type="submit" loading={save.isPending} disabled={!isDirty}>
          Save settings
        </Button>
      </div>
    </form>
  );
}

function SourceRow({ source }: { source: JobSource }) {
  const queryClient = useQueryClient();
  const boards = Array.isArray(source.config.boards) ? (source.config.boards as string[]) : null;
  const [boardText, setBoardText] = useState(boards?.join("\n") ?? "");
  const [boardError, setBoardError] = useState<string | null>(null);

  const update = useMutation({
    mutationFn: (body: { enabled?: boolean; config?: Record<string, unknown> }) =>
      settingsApi.updateSource(source.key, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keys.sources }),
  });

  const saveBoards = () => {
    const tokens = splitList(boardText.toLowerCase());
    const invalid = tokens.filter((t) => !BOARD_TOKEN_PATTERN.test(t));
    if (invalid.length) {
      setBoardError(`Invalid board token(s): ${invalid.join(", ")}`);
      return;
    }
    setBoardError(null);
    update.mutate({ config: { ...source.config, boards: tokens } });
  };

  return (
    <div className="space-y-3 px-5 py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="flex items-center gap-2 font-medium text-fg">
            {source.name}
            {!source.supported && <Badge tone="warning">No collector yet</Badge>}
          </p>
          <p className="text-xs text-muted">
            {source.last_success_at ? `Last successful collection ${formatRelative(source.last_success_at)}` : "Never collected"}
          </p>
        </div>
        <label className="flex items-center gap-2 text-sm text-fg">
          <input
            type="checkbox"
            className="size-4 accent-[var(--accent)]"
            checked={source.enabled}
            disabled={update.isPending}
            onChange={(e) => update.mutate({ enabled: e.target.checked })}
          />
          Enabled
        </label>
      </div>
      {boards && (
        <div className="space-y-2">
          <Field
            label="Greenhouse board tokens"
            error={boardError ?? undefined}
            hint="One per line. The token is the last part of boards.greenhouse.io/<token>."
          >
            {(aria) => <Textarea rows={4} value={boardText} onChange={(e) => setBoardText(e.target.value)} {...aria} />}
          </Field>
          <Button variant="secondary" size="sm" onClick={saveBoards} loading={update.isPending}>
            Save boards
          </Button>
        </div>
      )}
      {update.isError && <p className="text-sm text-danger">{errorMessage(update.error)}</p>}
    </div>
  );
}

export function SettingsPage() {
  const collection = useQuery({ queryKey: keys.collection, queryFn: settingsApi.getCollection });
  const sources = useQuery({ queryKey: keys.sources, queryFn: settingsApi.sources });
  const { theme, setTheme } = useThemeStore();

  return (
    <>
      <PageHeader title="Settings" description="Job collection, sources, matching and appearance." />
      <div className="space-y-6">
        <Card>
          <CardHeader title="Job collection" description="What to collect and how often." />
          {collection.isPending ? (
            <div className="space-y-3 p-5">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-24 w-full" />
            </div>
          ) : collection.isError ? (
            <ErrorState error={collection.error} onRetry={() => collection.refetch()} />
          ) : (
            <CollectionSettingsForm settings={collection.data} />
          )}
        </Card>

        <MatchingSettingsCard />

        <ReminderSettingsCard />

        <Card>
          <CardHeader title="Job sources" description="Only official APIs and public job boards are used." />
          {sources.isPending ? (
            <div className="p-5">
              <Skeleton className="h-16 w-full" />
            </div>
          ) : sources.isError ? (
            <ErrorState error={sources.error} onRetry={() => sources.refetch()} />
          ) : (
            <div className="divide-y divide-line">
              {sources.data.map((source) => (
                <SourceRow key={source.key} source={source} />
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader title="Appearance" />
          <div className="max-w-xs px-5 py-5">
            <Field label="Theme">
              {(aria) => (
                <Select value={theme} onChange={(e) => setTheme(e.target.value as Theme)} {...aria}>
                  <option value="system">System</option>
                  <option value="light">Light</option>
                  <option value="dark">Dark</option>
                </Select>
              )}
            </Field>
          </div>
        </Card>
      </div>
    </>
  );
}
