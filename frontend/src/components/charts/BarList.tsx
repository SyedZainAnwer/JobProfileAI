import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

import { Tooltip } from "./Tooltip";

export interface BarItem {
  key: string;
  label: string;
  value: number;
  /** false paints the bar gray (de-emphasised); text never takes the bar colour. */
  emphasis?: boolean;
  tooltip?: ReactNode;
}

/** Horizontal bars: label, bar from a shared baseline, value at the tip. */
export function BarList({ items, unit, max }: { items: BarItem[]; unit: string; max?: number }) {
  const top = Math.max(1, max ?? Math.max(0, ...items.map((i) => i.value)));
  return (
    <ul className="space-y-[2px]">
      {items.map((item) => (
        <li
          key={item.key}
          tabIndex={0}
          aria-label={`${item.label}: ${item.value.toLocaleString("en")} ${unit}`}
          className="group relative grid grid-cols-[minmax(0,9rem)_1fr] items-center gap-3 rounded py-1 outline-offset-0 hover:bg-subtle"
        >
          <span className="truncate text-sm text-fg" title={item.label}>
            {item.label}
          </span>
          <span className="pr-10">
            <span className="relative block h-3">
              <span
                aria-hidden
                className={cn(
                  "absolute inset-y-0 left-0 rounded-r-[4px]",
                  item.emphasis === false ? "bg-chart-muted" : "bg-chart-1",
                )}
                style={{ width: item.value ? `${Math.max(1, (item.value / top) * 100)}%` : 0 }}
              />
              <span
                className="absolute top-1/2 -translate-y-1/2 pl-2 text-xs leading-none text-muted tabular-nums"
                style={{ left: `${(item.value / top) * 100}%` }}
              >
                {item.value.toLocaleString("en")}
              </span>
            </span>
          </span>
          {item.tooltip && <Tooltip className="left-36 top-full mt-1">{item.tooltip}</Tooltip>}
        </li>
      ))}
    </ul>
  );
}
