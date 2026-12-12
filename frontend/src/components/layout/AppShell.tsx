import { Link, Outlet } from "@tanstack/react-router";
import {
  Bookmark,
  Briefcase,
  Compass,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Moon,
  Search,
  Settings,
  Sun,
  User,
  X,
  type LucideIcon,
} from "lucide-react";
import { useState } from "react";

import { useReminders } from "@/features/applications/queries";
import { useLogout, useSession } from "@/features/auth/useSession";
import { cn } from "@/lib/cn";
import { useThemeStore, type Theme } from "@/stores/themeStore";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  exact?: boolean;
}

export const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, exact: true },
  { to: "/jobs", label: "Discover Jobs", icon: Search },
  { to: "/saved", label: "Saved Jobs", icon: Bookmark },
  { to: "/studio", label: "Application Studio", icon: FileText },
  { to: "/applications", label: "My Applications", icon: Briefcase },
  { to: "/profile", label: "My Profile", icon: User },
  { to: "/settings", label: "Settings", icon: Settings },
];

const THEME_ICONS: Record<Theme, LucideIcon> = { light: Sun, dark: Moon, system: Monitor };
const NEXT_THEME: Record<Theme, Theme> = { light: "dark", dark: "system", system: "light" };

function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const session = useSession();
  const logout = useLogout();
  const { theme, setTheme } = useThemeStore();
  const ThemeIcon = THEME_ICONS[theme];
  const reminders = useReminders("open");
  const due = reminders.data?.overdue ?? 0;

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2.5 px-5 py-5">
        <div className="rounded-lg bg-accent p-1.5 text-accent-fg">
          <Compass aria-hidden className="size-4" />
        </div>
        <span className="font-semibold text-fg">JobPilot AI</span>
      </div>
      <nav aria-label="Main" className="flex-1 space-y-0.5 px-3">
        {NAV_ITEMS.map(({ to, label, icon: Icon, exact }) => (
          <Link
            key={to}
            to={to}
            onClick={onNavigate}
            activeOptions={{ exact: exact ?? false, includeSearch: false }}
            className="flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted transition-colors hover:bg-subtle hover:text-fg data-[status=active]:bg-accent-soft data-[status=active]:font-medium data-[status=active]:text-accent"
          >
            <Icon aria-hidden className="size-4" />
            {label}
            {to === "/applications" && due > 0 && (
              <span
                className="ml-auto rounded-full bg-warning-soft px-2 text-xs font-medium text-warning"
                title={`${due} reminder(s) due`}
              >
                {due}
                <span className="sr-only"> reminders due</span>
              </span>
            )}
          </Link>
        ))}
      </nav>
      <div className="space-y-1 border-t border-line p-3">
        <button
          type="button"
          onClick={() => setTheme(NEXT_THEME[theme])}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted hover:bg-subtle hover:text-fg"
        >
          <ThemeIcon aria-hidden className="size-4" />
          Theme: {theme[0]!.toUpperCase() + theme.slice(1)}
        </button>
        <button
          type="button"
          onClick={() => logout.mutate()}
          className="flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted hover:bg-subtle hover:text-fg"
        >
          <LogOut aria-hidden className="size-4" />
          <span className="truncate">Sign out {session.data ? `(${session.data.user.email})` : ""}</span>
        </button>
      </div>
    </div>
  );
}

export function AppShell() {
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="min-h-screen bg-surface lg:grid lg:grid-cols-[15rem_1fr]">
      <aside className="sticky top-0 hidden h-screen border-r border-line bg-panel lg:block">
        <Sidebar />
      </aside>

      <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-line bg-panel px-4 py-3 lg:hidden">
        <button
          type="button"
          aria-label="Open navigation"
          onClick={() => setMobileOpen(true)}
          className="rounded-lg p-1.5 text-muted hover:bg-subtle"
        >
          <Menu className="size-5" />
        </button>
        <span className="font-semibold text-fg">JobPilot AI</span>
      </header>

      {mobileOpen && (
        <div className="fixed inset-0 z-30 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 bg-black/40"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="absolute inset-y-0 left-0 w-64 border-r border-line bg-panel">
            <button
              type="button"
              aria-label="Close navigation"
              onClick={() => setMobileOpen(false)}
              className="absolute top-4 right-3 rounded-lg p-1.5 text-muted hover:bg-subtle"
            >
              <X className="size-5" />
            </button>
            <Sidebar onNavigate={() => setMobileOpen(false)} />
          </aside>
        </div>
      )}

      <main className={cn("min-w-0 px-4 py-6 sm:px-6 lg:px-10 lg:py-8")}>
        <div className="mx-auto max-w-6xl">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-fg">{title}</h1>
        {description && <p className="mt-1 text-sm text-muted">{description}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}
