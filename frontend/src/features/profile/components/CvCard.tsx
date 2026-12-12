import { Download, FileText, Plus, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardHeader } from "@/components/ui/Card";
import { formatRelative } from "@/lib/format";
import { errorMessage } from "@/services/api/client";
import { profileApi } from "@/services/api/endpoints";
import type { CvUpload } from "@/types/api";

import { useCvDocuments, useDeleteCv, useUploadCv } from "../queries";

const MAX_MB = 10;
const DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document";
const ACCEPTED = ["application/pdf", DOCX];

interface CvCardProps {
  profileExists: boolean;
  /** Adds a skill to the (unsaved) profile form. Returns false if it is already listed. */
  onAddSkill: (name: string) => boolean;
  onAddLanguage: (name: string) => boolean;
}

export function CvCard({ profileExists, onAddSkill, onAddLanguage }: CvCardProps) {
  const documents = useCvDocuments(profileExists);
  const upload = useUploadCv();
  const remove = useDeleteCv();
  const input = useRef<HTMLInputElement>(null);
  const [result, setResult] = useState<CvUpload | null>(null);
  const [added, setAdded] = useState<string[]>([]);
  const [clientError, setClientError] = useState<string | null>(null);

  const onFile = (file: File | undefined) => {
    setClientError(null);
    if (!file) return;
    if (file.type && !ACCEPTED.includes(file.type)) return setClientError("Only PDF and Word (.docx) files are supported.");
    if (file.size > MAX_MB * 1024 * 1024) return setClientError(`The file is larger than ${MAX_MB} MB.`);
    upload.mutate(file, {
      onSuccess: (data) => {
        setResult(data);
        setAdded([]);
      },
    });
    if (input.current) input.current.value = "";
  };

  return (
    <Card>
      <CardHeader
        title="Master CV"
        description="Upload your CV as PDF or Word (.docx). The original is kept unchanged; found skills are suggested, never added automatically."
      />
      <div className="space-y-4 px-5 py-4">
        {!profileExists ? (
          <p className="text-sm text-muted">Save your profile first, then upload your CV.</p>
        ) : (
          <>
            <input
              ref={input}
              type="file"
              accept={`application/pdf,.pdf,${DOCX},.docx`}
              className="sr-only"
              id="cv-upload"
              onChange={(event) => onFile(event.target.files?.[0])}
            />
            <Button variant="secondary" loading={upload.isPending} onClick={() => input.current?.click()}>
              {!upload.isPending && <Upload aria-hidden className="size-4" />}
              Upload CV
            </Button>
            {(clientError || upload.isError) && (
              <p role="alert" className="text-sm text-danger">
                {clientError ?? errorMessage(upload.error)}
              </p>
            )}

            {result && (result.suggestions.skills.length > 0 || result.suggestions.languages.length > 0) && (
              <div className="rounded-lg border border-line p-3">
                <p className="mb-2 text-sm text-fg">Found in your CV but not in your profile – add what is correct:</p>
                <div className="flex flex-wrap gap-1.5">
                  {result.suggestions.skills.map((skill) => (
                    <SuggestionButton
                      key={skill}
                      label={skill}
                      done={added.includes(skill)}
                      onClick={() => onAddSkill(skill) && setAdded((a) => [...a, skill])}
                    />
                  ))}
                  {result.suggestions.languages.map((language) => (
                    <SuggestionButton
                      key={language}
                      label={`${language} (language)`}
                      done={added.includes(language)}
                      onClick={() => onAddLanguage(language) && setAdded((a) => [...a, language])}
                    />
                  ))}
                </div>
                {added.length > 0 && <p className="mt-2 text-xs text-muted">Added to the form below – remember to save.</p>}
              </div>
            )}
            {result && (
              <details className="text-sm">
                <summary className="cursor-pointer text-muted hover:text-fg">Show extracted text</summary>
                <pre className="mt-2 max-h-72 overflow-auto rounded-lg bg-subtle p-3 text-xs whitespace-pre-wrap text-fg">
                  {result.document.extracted_text}
                </pre>
              </details>
            )}

            {documents.data && documents.data.length > 0 && (
              <ul className="divide-y divide-line rounded-lg border border-line">
                {documents.data.map((doc) => (
                  <li key={doc.id} className="flex items-center gap-3 px-3 py-2 text-sm">
                    <FileText aria-hidden className="size-4 shrink-0 text-muted" />
                    <span className="min-w-0 flex-1">
                      <span className="block truncate text-fg">{doc.original_filename}</span>
                      <span className="text-xs text-muted">
                        {doc.page_count == null ? "Word" : `${doc.page_count} ${doc.page_count === 1 ? "page" : "pages"}`} ·
                        uploaded{" "}
                        {formatRelative(doc.uploaded_at)}
                      </span>
                    </span>
                    {doc.is_master && <Badge tone="accent">Current</Badge>}
                    <a
                      href={profileApi.cvFileUrl(doc.id)}
                      className="rounded-md p-1.5 text-muted hover:bg-subtle hover:text-fg"
                      aria-label={`Download ${doc.original_filename}`}
                    >
                      <Download aria-hidden className="size-4" />
                    </a>
                    <Button
                      variant="ghost"
                      size="sm"
                      aria-label={`Delete ${doc.original_filename}`}
                      onClick={() => {
                        if (window.confirm(`Delete ${doc.original_filename}?`)) remove.mutate(doc.id);
                      }}
                    >
                      <Trash2 aria-hidden className="size-4" />
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
      </div>
    </Card>
  );
}

function SuggestionButton({ label, done, onClick }: { label: string; done: boolean; onClick: () => void }) {
  return (
    <button
      type="button"
      disabled={done}
      onClick={onClick}
      className="inline-flex items-center gap-1 rounded-md border border-line px-2 py-0.5 text-xs text-fg hover:bg-subtle disabled:opacity-50"
    >
      {!done && <Plus aria-hidden className="size-3" />}
      {label}
      {done && " ✓"}
    </button>
  );
}
