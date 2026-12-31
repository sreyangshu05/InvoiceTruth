import { Link, Navigate, Outlet, useLocation } from "react-router";

import { useAuth } from "@/contexts/useAuth";

export function AdminControlShell() {
  const { authenticated, user, loading, signOut } = useAuth();
  const location = useLocation();

  if (loading)
    return (
      <div className="grid min-h-screen place-items-center text-sm text-[var(--color-text-secondary)]">
        Checking staff session…
      </div>
    );
  if (!authenticated) {
    const next = `${location.pathname}${location.search}${location.hash}`;
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />;
  }

  return (
    <div className="min-h-screen bg-[var(--color-canvas)]">
      <header className="border-b border-[var(--color-border)] bg-[var(--color-surface)]">
        <div className="mx-auto flex max-w-[1440px] items-center justify-between gap-4 px-5 py-3 sm:px-8">
          <Link
            to="/"
            className="flex items-center gap-3 rounded focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-[var(--color-action)] text-sm font-bold text-[var(--color-action-text)]">
              IT
            </span>
            <span>
              <span className="block text-sm font-bold text-[var(--color-text)]">InvoiceTruth</span>
              <span className="block text-xs text-[var(--color-text-muted)]">Platform staff</span>
            </span>
          </Link>
          <div className="flex items-center gap-3 text-sm">
            <span className="hidden text-[var(--color-text-secondary)] sm:inline">
              {user?.email}
            </span>
            <button
              type="button"
              onClick={() => void signOut()}
              className="rounded-lg border border-[var(--color-border)] px-3 py-2 font-medium text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)]"
            >
              Sign out
            </button>
          </div>
        </div>
      </header>
      <Outlet />
    </div>
  );
}
