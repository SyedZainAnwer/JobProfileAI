import { getRouteApi } from "@tanstack/react-router";
import { FileText } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Card, CardHeader } from "@/components/ui/Card";
import { EmptyState, ErrorState, Skeleton } from "@/components/ui/States";
import { useProfile } from "@/features/profile/queries";

import { DocumentEditor } from "./components/DocumentEditor";
import { GenerateCard } from "./components/GenerateCard";
import { JobPicker } from "./components/JobPicker";
import { VersionList } from "./components/VersionList";
import { useDocument } from "./queries";
import type { StudioSearch } from "./search";

const route = getRouteApi("/studio");

export function StudioPage() {
  const search = route.useSearch();
  const navigate = route.useNavigate();
  const profile = useProfile();
  const doc = useDocument(search.doc);
  const type = search.type ?? doc.data?.doc_type ?? "cv";
  const setSearch = (next: Partial<StudioSearch>) =>
    navigate({ search: (prev: StudioSearch) => ({ ...prev, ...next }), replace: true });

  return (
    <>
      <PageHeader
        title="Application Studio"
        description="Tailored CVs, cover letters and answers, built only from facts in your profile."
      />
      {profile.data === null && (
        <Card className="mb-4">
          <EmptyState
            icon={FileText}
            title="Create your profile first"
            description="Documents are generated from your profile only. Fill it in on the Profile page."
          />
        </Card>
      )}
      <div className="grid items-start gap-4 lg:grid-cols-[340px_minmax(0,1fr)]">
        <div className="space-y-4">
          <Card>
            <CardHeader title="Job" />
            <div className="px-5 py-4">
              <JobPicker jobId={search.jobId} onChange={(jobId) => setSearch({ jobId, doc: undefined })} />
            </div>
          </Card>
          {search.jobId != null && (
            <>
              <GenerateCard
                jobId={search.jobId}
                type={type}
                onTypeChange={(t) => setSearch({ type: t, doc: undefined })}
                onGenerated={(created) => setSearch({ doc: created.id, type: created.doc_type })}
              />
              <VersionList
                jobId={search.jobId}
                type={type}
                selected={search.doc}
                onSelect={(id) => setSearch({ doc: id })}
              />
            </>
          )}
        </div>
        <div className="min-w-0">
          {search.doc == null ? (
            <Card>
              <EmptyState
                icon={FileText}
                title={search.jobId == null ? "Choose a job" : "Generate or open a version"}
                description="Drafts use only your profile. Anything the generator cannot know is marked as a [placeholder] for you to fill in."
              />
            </Card>
          ) : doc.isPending ? (
            <Card className="p-5">
              <Skeleton className="h-96 w-full" />
            </Card>
          ) : doc.isError ? (
            <Card>
              <ErrorState error={doc.error} onRetry={() => doc.refetch()} />
            </Card>
          ) : (
            <DocumentEditor doc={doc.data} onSaved={(created) => setSearch({ doc: created.id })} />
          )}
        </div>
      </div>
    </>
  );
}
