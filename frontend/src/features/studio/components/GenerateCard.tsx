import { useQuery } from "@tanstack/react-query";
import { Sparkles, Wand2 } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { Field, Select } from "@/components/ui/Field";
import { cn } from "@/lib/cn";
import { errorMessage } from "@/services/api/client";
import { matchingApi } from "@/services/api/endpoints";
import type { DocumentDetail, DocumentLanguage, DocumentType } from "@/types/api";

import { DOC_TYPE_LABELS, DOC_TYPES } from "../labels";
import { useGenerateDocument, useTemplates } from "../queries";

interface GenerateCardProps {
  jobId: number;
  type: DocumentType;
  onTypeChange: (type: DocumentType) => void;
  onGenerated: (doc: DocumentDetail) => void;
}

export function GenerateCard({ jobId, type, onTypeChange, onGenerated }: GenerateCardProps) {
  const [language, setLanguage] = useState<DocumentLanguage>("en");
  const [template, setTemplate] = useState("");
  const [useAi, setUseAi] = useState(false);
  const templates = useTemplates();
  const ai = useQuery({ queryKey: ["matching", "ai"], queryFn: matchingApi.aiStatus, staleTime: 30_000 });
  const generate = useGenerateDocument();
  const llm = ai.data?.llm;
  const aiReady = llm?.available === true;

  const run = () =>
    generate.mutate(
      { job_id: jobId, type, language, template: type === "cv" && template ? template : null, use_ai: useAi && aiReady },
      { onSuccess: onGenerated },
    );

  return (
    <Card>
      <CardHeader title="Generate" description="A new version from your profile. Earlier versions are kept." />
      <div className="space-y-4 px-5 py-4">
        <div role="radiogroup" aria-label="Document type" className="grid grid-cols-3 gap-1 rounded-lg bg-subtle p-1">
          {DOC_TYPES.map((t) => (
            <button
              key={t}
              type="button"
              role="radio"
              aria-checked={type === t}
              onClick={() => onTypeChange(t)}
              className={cn(
                "rounded-md px-2 py-1.5 text-xs font-medium transition-colors",
                type === t ? "bg-panel text-fg shadow-sm" : "text-muted hover:text-fg",
              )}
            >
              {DOC_TYPE_LABELS[t]}
            </button>
          ))}
        </div>
        <div className="grid grid-cols-2 gap-3">
          <Field label="Language">
            {(props) => (
              <Select {...props} value={language} onChange={(e) => setLanguage(e.target.value as DocumentLanguage)}>
                <option value="en">English</option>
                <option value="de">German</option>
              </Select>
            )}
          </Field>
          {type === "cv" && (
            <Field label="Template">
              {(props) => (
                <Select {...props} value={template} onChange={(e) => setTemplate(e.target.value)}>
                  <option value="">Suggested</option>
                  {templates.data?.map((t) => (
                    <option key={t.key} value={t.key} title={t.description}>
                      {t.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
        </div>
        <label className={cn("flex items-start gap-2 text-sm", aiReady ? "text-fg" : "text-muted")}>
          <input
            type="checkbox"
            className="mt-0.5"
            checked={useAi && aiReady}
            disabled={!aiReady}
            onChange={(e) => setUseAi(e.target.checked)}
          />
          <span>
            Improve the wording with the local AI{llm ? ` (${llm.model})` : ""}
            <span className="block text-xs text-muted">
              {aiReady
                ? "Every AI sentence is checked against your profile; unsupported claims are removed. Can take a minute."
                : (llm?.detail ?? "Ollama is not available. The rule-based draft works without it.")}
            </span>
          </span>
        </label>
        <Button className="w-full" loading={generate.isPending} onClick={run}>
          {!generate.isPending && (useAi && aiReady ? <Sparkles aria-hidden className="size-4" /> : <Wand2 aria-hidden className="size-4" />)}
          {generate.isPending ? "Generating…" : `Generate ${DOC_TYPE_LABELS[type].toLowerCase()}`}
        </Button>
        {generate.isError && (
          <p role="alert" className="text-sm text-danger">
            {errorMessage(generate.error)}
          </p>
        )}
      </div>
    </Card>
  );
}
