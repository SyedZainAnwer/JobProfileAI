import { createRootRoute, createRoute, createRouter } from "@tanstack/react-router";

import { AppShell } from "@/components/layout/AppShell";
import { DashboardPage } from "@/features/dashboard/DashboardPage";
import { DiscoverJobsPage } from "@/features/jobs/DiscoverJobsPage";
import { JobDetailPage } from "@/features/jobs/JobDetailPage";
import { SavedJobsPage } from "@/features/jobs/SavedJobsPage";
import { jobSearchSchema } from "@/features/jobs/search";
import { ComingSoonPage } from "@/features/placeholder/ComingSoonPage";
import { SettingsPage } from "@/features/settings/SettingsPage";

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

const placeholder = (path: string, title: string, phase: number, description: string) =>
  createRoute({
    getParentRoute: () => rootRoute,
    path,
    component: () => <ComingSoonPage title={title} phase={phase} description={description} />,
  });

const settingsRoute = createRoute({ getParentRoute: () => rootRoute, path: "/settings", component: SettingsPage });
const savedRoute = createRoute({ getParentRoute: () => rootRoute, path: "/saved", component: SavedJobsPage });
const profileRoute = createRoute({
  getParentRoute: () => rootRoute,
  path: "/profile",
  component: () => (
    <ComingSoonPage title="My profile" phase={2} description="Manage experience, skills, education, languages and preferences." />
  ),
});

const routeTree = rootRoute.addChildren([
  dashboardRoute,
  jobsRoute,
  jobDetailRoute,
  savedRoute,
  placeholder("/studio", "Application Studio", 3, "Generate tailored CVs, cover letters and answers from your profile."),
  placeholder("/applications", "My applications", 4, "Track applications on a Kanban board with reminders."),
  profileRoute,
  settingsRoute,
]);

export const router = createRouter({ routeTree, defaultPreload: "intent", scrollRestoration: true });

declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router;
  }
}
