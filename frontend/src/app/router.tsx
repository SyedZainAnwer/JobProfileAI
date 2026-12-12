import { createRootRoute, createRoute, createRouter, lazyRouteComponent } from "@tanstack/react-router";

import { AppShell } from "@/components/layout/AppShell";
import { ApplicationsPage } from "@/features/applications/ApplicationsPage";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { DiscoverJobsPage } from "@/features/jobs/DiscoverJobsPage";
import { JobDetailPage } from "@/features/jobs/JobDetailPage";
import { SavedJobsPage } from "@/features/jobs/SavedJobsPage";
import { jobSearchSchema } from "@/features/jobs/search";
import { ProfilePage } from "@/features/profile/ProfilePage";
import { SettingsPage } from "@/features/settings/SettingsPage";
import { studioSearchSchema } from "@/features/studio/search";

import { AuthGate } from "./AuthGate";

const rootRoute = createRootRoute({
  component: () => (
    <AuthGate>
      <AppShell />
    </AuthGate>
  ),
});

const dashboardRoute = createRoute({ getParentRoute: () => rootRoute, path: "/", component: DashboardPage });

const jobsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/jobs",
  validateSearch: (search) => jobSearchSchema.parse(search),
  component: DiscoverJobsPage,
});

const jobDetailRoute = createRoute({ getParentRoute: () => rootRoute, path: "/jobs/$jobId", component: JobDetailPage });

const settingsRoute = createRoute({ getParentRoute: () => rootRoute, path: "/settings", component: SettingsPage });
const savedRoute = createRoute({ getParentRoute: () => rootRoute, path: "/saved", component: SavedJobsPage });
const profileRoute = createRoute({ getParentRoute: () => rootRoute, path: "/profile", component: ProfilePage });
const applicationsRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/applications",
  component: ApplicationsPage,
});
const applicationDetailRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/applications/$applicationId",
  component: lazyRouteComponent(() => import("@/features/applications/ApplicationDetailPage"), "ApplicationDetailPage"),
});
const studioRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/studio",
  validateSearch: (search) => studioSearchSchema.parse(search),
  // Loaded on first visit: the editor is the largest page and not needed for browsing jobs.
  component: lazyRouteComponent(() => import("@/features/studio/StudioPage"), "StudioPage"),
});

const routeTree = rootRoute.addChildren([
  dashboardRoute,
  jobsRoute,
  jobDetailRoute,
  savedRoute,
  studioRoute,
  applicationsRoute,
  applicationDetailRoute,
  profileRoute,
  settingsRoute,
]);

export const router = createRouter({ routeTree, defaultPreload: "intent", scrollRestoration: true });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
