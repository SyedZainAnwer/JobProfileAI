import { Tooltip } from "./Tooltip";

export interface Column {
  key: string;
  /** Short axis label, e.g. "May 11". */
  label: string;
  /** Full label for tooltip and screen readers, e.g. "Week of May 11, 2026". */
  title: string;
  value: number;
}

const HEIGHT = 160;

function scale(max: number): number[] {
  const step = Math.max(1, Math.ceil(max / 4));
  return [0, step, step * 2, step * 3, step * 4];
}

/** Vertical columns over time: one series, so no legend; the tallest column carries its value. */
export function ColumnChart({ columns, unit }: { columns: Column[]; unit: string }) {
  const max = Math.max(0, ...columns.map((c) => c.value));
  const ticks = scale(max);
  const top = ticks[ticks.length - 1] ?? 1;
  const peak = max > 0 ? columns.findIndex((c) => c.value === max) : -1;
  const labelled = new Set([0, Math.floor((columns.length - 1) / 2), columns.length - 1]);
  return (
    <div className="flex gap-2 pt-5">
      <div aria-hidden className="relative w-6 shrink-0 text-right text-[11px] text-muted tabular-nums" style={{ height: HEIGHT }}>
        {ticks
          .filter((_, i) => i % 2 === 0)
          .map((t) => (
            <span key={t} className="absolute right-0 translate-y-1/2" style={{ bottom: `${(t / top) * 100}%` }}>
              {t}
            </span>
          ))}
      </div>
      <div className="min-w-0 flex-1">
        <div className="relative" style={{ height: HEIGHT }}>
          {ticks.slice(1).map((t) => (
            <div key={t} aria-hidden className="absolute inset-x-0 border-t border-line" style={{ bottom: `${(t / top) * 100}%` }} />
          ))}
          <ol className="absolute inset-0 flex items-end gap-[2px] border-b border-muted/60">
            {columns.map((c, i) => (
              <li
                key={c.key}
                tabIndex={0}
                aria-label={`${c.title}: ${c.value} ${unit}`}
                className="group relative flex h-full flex-1 items-end justify-center outline-offset-0 hover:bg-subtle/60"
              >
                {c.value > 0 && (
                  <span
                    aria-hidden
                    className="relative w-full max-w-6 rounded-t-[4px] bg-chart-1"
                    style={{ height: `${(c.value / top) * 100}%` }}
                  >
                    {i === peak && (
                      <span className="absolute inset-x-0 -top-5 text-center text-xs text-fg tabular-nums">{c.value}</span>
                    )}
                  </span>
                )}
                <Tooltip className="bottom-full left-1/2 mb-1 -translate-x-1/2">
                  <span className="block text-muted">{c.title}</span>
                  <span className="tabular-nums">
                    {c.value} {unit}
                  </span>
                </Tooltip>
              </li>
            ))}
          </ol>
        </div>
        <div aria-hidden className="mt-1.5 flex gap-[2px] text-[11px] text-muted">
          {columns.map((c, i) => (
            <span key={c.key} className="flex-1 overflow-visible whitespace-nowrap text-center">
              {labelled.has(i) ? c.label : ""}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}
