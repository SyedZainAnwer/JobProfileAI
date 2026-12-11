import "@testing-library/jest-dom/vitest";

import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Vitest globals are off, so register Testing Library's DOM cleanup explicitly.
afterEach(() => cleanup());

// jsdom does not implement scrolling; the router's scroll restoration calls it.
window.scrollTo = () => {};
