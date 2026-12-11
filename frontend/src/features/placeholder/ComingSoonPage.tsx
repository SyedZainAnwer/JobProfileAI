import { Hammer } from "lucide-react";

import { PageHeader } from "@/components/layout/AppShell";
import { Card } from "@/components/ui/Card";
import { EmptyState } from "@/components/ui/States";

export function ComingSoonPage({ title, phase, description }: { title: string; phase: number; description: string }) {
  return (
    <>
      <PageHeader title={title} />
      <Card>
        <EmptyState icon={Hammer} title={`Planned for Phase ${phase}`} description={description} />
      </Card>
    </>
  );
}
