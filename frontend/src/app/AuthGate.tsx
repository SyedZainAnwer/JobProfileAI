import type { ReactNode } from "react";

import { Spinner } from "@/components/ui/Spinner";
import { ErrorState } from "@/components/ui/States";
import { LoginPage } from "@/features/auth/LoginPage";
import { useSession } from "@/features/auth/useSession";

/** Shows the login page until a session exists. */
export function AuthGate({ children }: { children: ReactNode }) {
  const session = useSession();

  if (session.isPending) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <Spinner label="Loading…" />
      </div>
    );
  }
  if (session.isError) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <ErrorState error={session.error} onRetry={() => session.refetch()} />
      </div>
    );
  }
  return session.data ? <>{children}</> : <LoginPage />;
}
