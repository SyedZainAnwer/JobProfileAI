import { Card } from "@/components/ui/Card";
import { Skeleton } from "@/components/ui/States";

/** A KPI: label, one big number, an optional line of context. */
export function StatTile({ label, value, hint }: { label: string; value: string | number | undefined; hint?: string }) {
  return (
    <Card className="p-4">
      <p className="text-sm text-muted">{label}</p>
      {value === undefined ? (
        <Skeleton className="mt-2 h-8 w-16" />
      ) : (
        <p className="mt-1 text-3xl font-semibold tracking-tight text-fg">
          {typeof value === "number" ? value.toLocaleString("en") : value}
        </p>
      )}
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}
