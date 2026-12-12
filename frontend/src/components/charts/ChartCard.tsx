import { Table2, BarChart3 } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

import { Card, CardHeader } from "@/components/ui/Card";

export interface ChartTable {
  columns: string[];
  rows: (string | number)[][];
}

/** A titled chart with a table view of the same numbers. */
export function ChartCard({
  title,
  description,
  table,
  legend,
  empty,
  children,
}: {
  title: string;
  description?: ReactNode;
  table: ChartTable;
  legend?: ReactNode;
  /** Shown instead of the chart when there is nothing to plot. */
  empty?: string;
  children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  const captionId = useId();
  const isEmpty = table.rows.length === 0 || Boolean(empty);
  return (
    <Card className="flex flex-col">
      <CardHeader
        title={title}
        description={description}
        actions={
          !isEmpty && (
            <button
              type="button"
              aria-pressed={asTable}
              onClick={() => setAsTable((v) => !v)}
              className="flex items-center gap-1.5 rounded-md px-2 py-1 text-xs text-muted hover:bg-subtle hover:text-fg"
            >
              {asTable ? <BarChart3 aria-hidden className="size-3.5" /> : <Table2 aria-hidden className="size-3.5" />}
              {asTable ? "Chart" : "Table"}
            </button>
          )
        }
      />
      <div className="flex-1 px-5 py-4">
        {isEmpty ? (
          <p className="py-6 text-center text-sm text-muted">{empty ?? "No data yet."}</p>
        ) : asTable ? (
          <table className="w-full text-sm" aria-describedby={captionId}>
            <caption id={captionId} className="sr-only">
              {title}
            </caption>
            <thead>
              <tr className="border-b border-line text-left text-xs text-muted">
                {table.columns.map((c, i) => (
                  <th key={c} scope="col" className={i === 0 ? "py-1.5 font-medium" : "py-1.5 text-right font-medium"}>
                    {c}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {table.rows.map((row, r) => (
                <tr key={r} className="border-b border-line last:border-0">
                  {row.map((cell, i) => (
                    <td key={i} className={i === 0 ? "py-1.5 text-fg" : "py-1.5 text-right text-fg tabular-nums"}>
                      {cell}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        ) : (
          <>
            {legend && <div className="mb-3 flex flex-wrap gap-4 text-xs text-muted">{legend}</div>}
            {children}
          </>
        )}
      </div>
    </Card>
  );
}

export function LegendItem({ swatch, label }: { swatch: "chart-1" | "chart-muted"; label: string }) {
  return (
    <span className="flex items-center gap-1.5">
      <span aria-hidden className={swatch === "chart-1" ? "size-2.5 rounded-sm bg-chart-1" : "size-2.5 rounded-sm bg-chart-muted"} />
      {label}
    </span>
  );
}
