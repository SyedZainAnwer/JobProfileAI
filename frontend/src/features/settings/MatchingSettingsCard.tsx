import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, XCircle } from "lucide-react";
import { useEffect } from "react";
import { useForm, useWatch } from "react-hook-form";

import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Input } from "@/components/ui/Field";
import { ErrorState, Skeleton } from "@/components/ui/States";
import { errorMessage } from "@/services/api/client";
import { matchingApi } from "@/services/api/endpoints";
import type { MatchingWeights, ProviderStatus } from "@/types/api";

import { DEFAULT_WEIGHTS, WEIGHT_FIELDS, weightsSchema, type WeightsInput, type WeightsValues } from "./matchingSchema";

const keys = { settings: ["matching", "settings"] as const, ai: ["matching", "ai"] as const };

function WeightsForm({ weights }: { weights: MatchingWeights }) {
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: (values: MatchingWeights) => matchingApi.putSettings({ weights: values }),
    onSuccess: (data) => {
      queryClient.setQueryData(keys.settings, data);
      void queryClient.invalidateQueries({ queryKey: ["matching", "status"] });
    },
  });
  const form = useForm<WeightsInput, unknown, WeightsValues>({
    resolver: zodResolver(weightsSchema),
    defaultValues: weights,
  });
  useEffect(() => form.reset(weights), [weights, form]);
  const values = useWatch({ control: form.control });
  const total = WEIGHT_FIELDS.reduce((sum, f) => sum + (Number(values[f.key]) || 0), 0);

  return (
    <form noValidate onSubmit={form.handleSubmit((v) => save.mutate(v))} className="space-y-4 px-5 py-5">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {WEIGHT_FIELDS.map((f) => (
          <Field key={f.key} label={f.label}>
            {(aria) => <Input {...aria} type="number" min={0} max={100} {...form.register(f.key)} />}
          </Field>
        ))}
      </div>
      <p className={total === 100 ? "text-sm text-muted" : "text-sm text-danger"} aria-live="polite">
        Total: {total} / 100{form.formState.errors.technical?.message && ` – ${form.formState.errors.technical.message}`}
      </p>
      {save.isError && <p className="text-sm text-danger">{errorMessage(save.error)}</p>}
      <div className="flex gap-2">
        <Button type="submit" loading={save.isPending} disabled={!form.formState.isDirty}>
          Save weights
        </Button>
        <Button variant="ghost" onClick={() => form.reset(DEFAULT_WEIGHTS, { keepDefaultValues: true })}>
          Reset to defaults
        </Button>
      </div>
      <p className="text-xs text-muted">Changing weights re-scores all jobs in the background.</p>
    </form>
  );
}

function Provider({ name, status }: { name: string; status: ProviderStatus }) {
  return (
    <div className="flex items-start gap-3 py-3">
      {status.available ? (
        <CheckCircle2 aria-hidden className="mt-0.5 size-4 shrink-0 text-success" />
      ) : (
        <XCircle aria-hidden className="mt-0.5 size-4 shrink-0 text-muted" />
      )}
      <div className="min-w-0 text-sm">
        <p className="font-medium text-fg">
          {name} <span className="font-normal text-muted">· {status.model}</span>
        </p>
        <p className="text-muted">{status.available ? "Available" : (status.detail ?? "Not available")}</p>
      </div>
    </div>
  );
}

export function MatchingSettingsCard() {
  const settings = useQuery({ queryKey: keys.settings, queryFn: matchingApi.getSettings });
  const ai = useQuery({ queryKey: keys.ai, queryFn: matchingApi.aiStatus, staleTime: 30_000 });

  return (
    <Card>
      <CardHeader
        title="Matching"
        description="How the match score is weighted. Scores are computed locally and deterministically."
      />
      {settings.isPending ? (
        <div className="p-5">
          <Skeleton className="h-16 w-full" />
        </div>
      ) : settings.isError ? (
        <ErrorState error={settings.error} onRetry={() => settings.refetch()} />
      ) : (
        <WeightsForm weights={settings.data.weights} />
      )}
      <div className="border-t border-line px-5 py-2">
        <h3 className="pt-3 text-sm font-semibold text-fg">Local AI</h3>
        {ai.isPending ? (
          <Skeleton className="my-3 h-10 w-full" />
        ) : ai.isError ? (
          <p className="py-3 text-sm text-danger">{errorMessage(ai.error)}</p>
        ) : (
          <div className="divide-y divide-line">
            <Provider name="Semantic similarity (Sentence Transformers)" status={ai.data.embeddings} />
            <Provider name="Requirement extraction & explanations (Ollama)" status={ai.data.llm} />
          </div>
        )}
        <p className="pb-3 text-xs text-muted">Both are optional. Without them, matching uses the rule-based analysis only.</p>
      </div>
    </Card>
  );
}
