/** Several ratios against the same whole, each as a filled track with "part of whole" beside it. */
export function MeterList({ items }: { items: { key: string; label: string; part: number; whole: number }[] }) {
  return (
    <ul className="space-y-4">
      {items.map((item) => {
        const ratio = item.whole ? item.part / item.whole : 0;
        return (
          <li key={item.key}>
            <div className="mb-1.5 flex items-baseline justify-between gap-3 text-sm">
              <span className="text-fg">{item.label}</span>
              <span className="text-muted tabular-nums">
                {item.whole ? `${Math.round(ratio * 100)}%` : "–"}{" "}
                <span className="text-xs">
                  ({item.part} of {item.whole})
                </span>
              </span>
            </div>
            <div
              role="meter"
              aria-label={item.label}
              aria-valuemin={0}
              aria-valuemax={item.whole}
              aria-valuenow={item.part}
              aria-valuetext={item.whole ? `${item.part} of ${item.whole}` : "No submitted applications"}
              className="h-2 overflow-hidden rounded-full bg-subtle"
            >
              <div className="h-full rounded-r-[4px] bg-chart-1" style={{ width: `${ratio * 100}%` }} />
            </div>
          </li>
        );
      })}
    </ul>
  );
}
