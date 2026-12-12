import type { ReactNode } from "react";

import { cn } from "@/lib/cn";

/** Shown on hover and on keyboard focus of the nearest `group` ancestor. Never the only place a value appears. */
export function Tooltip({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      role="tooltip"
      className={cn(
        "pointer-events-none absolute z-10 w-max max-w-60 rounded-md border border-line bg-panel px-2.5 py-1.5 text-xs text-fg shadow-lg",
        "invisible opacity-0 transition-opacity group-hover:visible group-hover:opacity-100 group-focus-visible:visible group-focus-visible:opacity-100",
        className,
      )}
    >
      {children}
    </span>
  );
}
