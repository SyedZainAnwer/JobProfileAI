import "./index.css";

import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { queryClient } from "./app/queryClient";
import { router } from "./app/router";
import { applyTheme, useThemeStore } from "./stores/themeStore";

applyTheme(useThemeStore.getState().theme);
window.matchMedia?.("(prefers-color-scheme: dark)").addEventListener("change", () => {
  applyTheme(useThemeStore.getState().theme);
});

const root = document.getElementById("root");
if (!root) throw new Error("Root element missing");

createRoot(root).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
