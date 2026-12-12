import { create } from "zustand";
import { persist } from "zustand/middleware";

import type { DashboardRange } from "@/types/api";

interface DashboardState {
  range: DashboardRange;
  setRange: (range: DashboardRange) => void;
}

export const useDashboardStore = create<DashboardState>()(
  persist((set) => ({ range: "90d", setRange: (range) => set({ range }) }), { name: "jobpilot-dashboard" }),
);
