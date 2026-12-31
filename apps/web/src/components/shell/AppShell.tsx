// InvoiceTruth Application Shell
//
// P05-003 — Global Application Shell Implementation
//
// STATUS: Implemented against the existing frontend foundation.
//
// The shell provides a consistent, reusable frame across all business
// modules. It integrates the header, sidebar, main content, organization
// context, navigation, and account actions.
//
// No mock data is used. User identity and organization context come from
// the backend via the AuthContext and OrganizationContext.
//

import { Link, Navigate, Outlet, useLocation, useParams } from "react-router";
import { useEffect, useRef, useState, type KeyboardEvent } from "react";

import { OrganizationSwitcher } from "@/components/organization/OrganizationSwitcher";
import { UserProfileMenu } from "@/components/auth/UserProfileMenu";
import { SidebarNavigation } from "@/components/navigation/SidebarNavigation";
import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";
import { IconOrganization } from "@/components/icons";
import { EmptyState } from "@/components/feedback";
import { GlobalSearch } from "@/components/dashboard/GlobalSearch";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

export function AppShell() {
  const { authenticated, user, loading: authLoading } = useAuth();
  const {
    activeOrganization,
    organizations,
    memberships,
    loading: orgLoading,
    error,
    switchOrganization,
  } = useOrganization();
  const {
    capabilities,
    loading: capabilitiesLoading,
    error: capabilitiesError,
  } = useOrganizationCapabilities();
  const { orgSlug } = useParams();
  const location = useLocation();
  const [mobileNavigationOpen, setMobileNavigationOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("invoicetruth.navigation.collapsed") === "true";
    } catch {
      return false;
    }
  });
  const mobileNavigationRef = useRef<HTMLElement>(null);
  const mobileNavigationCloseRef = useRef<HTMLButtonElement>(null);
  const mobileNavigationTriggerRef = useRef<HTMLButtonElement>(null);
  const wasMobileNavigationOpen = useRef(false);
  const organizationSelectionAttempt = useRef<string | null>(null);

  useEffect(() => {
    if (authLoading || orgLoading || !authenticated || !orgSlug) return;
    if (activeOrganization?.slug === orgSlug) {
      organizationSelectionAttempt.current = null;
      return;
    }

    const requestedOrganization = Object.values(organizations).find(
      (organization) => organization.slug === orgSlug,
    );
    const hasActiveMembership = requestedOrganization
      ? memberships.some(
          (membership) =>
            membership.organization_id === requestedOrganization.id &&
            membership.status === "active",
        )
      : false;
    if (!requestedOrganization || !hasActiveMembership) return;
    if (organizationSelectionAttempt.current === orgSlug) return;

    organizationSelectionAttempt.current = orgSlug;
    void switchOrganization(requestedOrganization.id).catch(() => {
      organizationSelectionAttempt.current = null;
    });
  }, [
    activeOrganization,
    authLoading,
    authenticated,
    memberships,
    orgLoading,
    orgSlug,
    organizations,
    switchOrganization,
  ]);

  useEffect(() => {
    if (!mobileNavigationOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previousOverflow;
    };
  }, [mobileNavigationOpen]);

  useEffect(() => {
    if (mobileNavigationOpen) {
      mobileNavigationCloseRef.current?.focus();
      wasMobileNavigationOpen.current = true;
    } else if (wasMobileNavigationOpen.current) {
      mobileNavigationTriggerRef.current?.focus();
      wasMobileNavigationOpen.current = false;
    }
  }, [mobileNavigationOpen]);

  const handleMobileNavigationKeyDown = (event: KeyboardEvent<HTMLElement>) => {
    if (event.key === "Escape") {
      event.preventDefault();
      setMobileNavigationOpen(false);
      return;
    }
    if (event.key !== "Tab") return;
    const focusable = mobileNavigationRef.current?.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    );
    if (!focusable?.length) return;
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    if (event.shiftKey && document.activeElement === first) {
      event.preventDefault();
      last.focus();
    } else if (!event.shiftKey && document.activeElement === last) {
      event.preventDefault();
      first.focus();
    }
  };

  const updateSidebarCollapsed = (collapsed: boolean) => {
    setSidebarCollapsed(collapsed);
    try {
      window.localStorage.setItem("invoicetruth.navigation.collapsed", String(collapsed));
    } catch {
      // The sidebar remains usable when browser storage is unavailable.
    }
  };

  if (authLoading) {
    return (
      <div className="p-8" role="status">
        Checking your session…
      </div>
    );
  }

  if (!authenticated) {
    const next = `${location.pathname}${location.search}${location.hash}`;
    return <Navigate to={`/login?next=${encodeURIComponent(next)}`} replace />;
  }

  // Determine the user's role in the active organization
  if (orgLoading || capabilitiesLoading) {
    return (
      <div className="min-h-screen bg-[var(--color-canvas)] flex items-center justify-center">
        <div className="text-[var(--color-text-secondary)]">Loading workspace&hellip;</div>
      </div>
    );
  }

  if (
    !activeOrganization ||
    activeOrganization.slug !== orgSlug ||
    !memberships.some(
      (membership) =>
        membership.organization_id === activeOrganization.id && membership.status === "active",
    )
  ) {
    return (
      <main className="mx-auto flex min-h-screen max-w-2xl items-center px-6">
        <EmptyState
          title="Workspace unavailable"
          description={error ?? "An authenticated organization session could not be verified."}
          action={
            <Link
              to="/"
              className="inline-flex rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
            >
              Choose an organization
            </Link>
          }
        />
      </main>
    );
  }

  if (capabilitiesError) {
    return (
      <main className="mx-auto flex min-h-screen max-w-2xl items-center px-6">
        <EmptyState title="Workspace unavailable" description={capabilitiesError} />
      </main>
    );
  }

  return (
    <div className="min-h-screen bg-[var(--color-canvas)] lg:flex">
      <a
        href="#main-content"
        className="sr-only z-[60] rounded bg-[var(--color-surface)] p-3 text-[var(--color-text)] focus:not-sr-only focus:fixed focus:left-3 focus:top-3"
      >
        Skip to content
      </a>
      <aside
        className={`sticky top-0 hidden h-dvh shrink-0 flex-col overflow-y-auto border-r border-[var(--color-border)] bg-[var(--color-surface)] transition-[width] duration-200 lg:flex ${sidebarCollapsed ? "w-[76px]" : "w-[248px]"}`}
      >
        <div className="border-b border-[var(--color-border)] p-4">
          <Link
            to={`/t/${activeOrganization.slug}/dashboard`}
            title="InvoiceTruth"
            aria-label="InvoiceTruth overview"
            className={`flex items-center gap-2 rounded text-base font-bold tracking-tight text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] ${sidebarCollapsed ? "justify-center" : ""}`}
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[var(--color-action)] text-sm text-[var(--color-action-text)]">
              IT
            </span>
            {!sidebarCollapsed && "InvoiceTruth"}
          </Link>
          {!sidebarCollapsed && (
            <div className="mt-4 flex items-center gap-2 rounded-lg bg-[var(--color-surface-subtle)] px-3 py-2 text-sm text-[var(--color-text-secondary)]">
              <IconOrganization className="h-4 w-4 shrink-0" />
              <span className="truncate font-medium text-[var(--color-text)]">
                {activeOrganization.name}
              </span>
            </div>
          )}
        </div>
        <SidebarNavigation
          orgSlug={activeOrganization.slug}
          capabilities={capabilities}
          collapsed={sidebarCollapsed}
          onCollapsedChange={updateSidebarCollapsed}
        />
      </aside>
      {mobileNavigationOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <button
            type="button"
            aria-label="Close navigation"
            className="absolute inset-0 h-full w-full bg-black/40"
            onClick={() => setMobileNavigationOpen(false)}
          />
          <aside
            ref={mobileNavigationRef}
            id="mobile-navigation"
            role="dialog"
            aria-modal="true"
            aria-label={`${activeOrganization.name} navigation`}
            onKeyDown={handleMobileNavigationKeyDown}
            className="relative h-full w-[min(20rem,85vw)] overflow-y-auto border-r border-[var(--color-border)] bg-[var(--color-surface)] shadow-xl"
          >
            <div className="flex items-center justify-between border-b border-[var(--color-border)] p-4">
              <div className="min-w-0">
                <Link
                  to={`/t/${activeOrganization.slug}/dashboard`}
                  className="font-bold text-[var(--color-text)]"
                  onClick={() => setMobileNavigationOpen(false)}
                >
                  InvoiceTruth
                </Link>
                <p className="mt-1 truncate text-xs text-[var(--color-text-secondary)]">
                  {activeOrganization.name}
                </p>
              </div>
              <button
                type="button"
                ref={mobileNavigationCloseRef}
                onClick={() => setMobileNavigationOpen(false)}
                className="rounded px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
              >
                Close
              </button>
            </div>
            <SidebarNavigation
              orgSlug={activeOrganization.slug}
              capabilities={capabilities}
              collapsed={false}
              onNavigate={() => setMobileNavigationOpen(false)}
            />
          </aside>
        </div>
      )}
      <div className="flex min-h-screen min-w-0 flex-1 flex-col">
        <header className="flex min-h-[var(--header-height)] flex-wrap items-center justify-between gap-x-3 gap-y-2 border-b border-[var(--color-border)] bg-[var(--color-surface)] px-[var(--page-gutter)] py-2">
          <div className="flex items-center gap-4">
            <button
              type="button"
              ref={mobileNavigationTriggerRef}
              onClick={() => setMobileNavigationOpen(true)}
              aria-expanded={mobileNavigationOpen}
              aria-controls="mobile-navigation"
              className="lg:hidden inline-flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1.5 text-sm text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
              aria-label="Open navigation"
            >
              <span className="w-4 h-4">
                <svg
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <line x1="3" x2="21" y1="6" y2="6" />
                  <line x1="3" x2="21" y1="12" y2="12" />
                  <line x1="3" x2="21" y1="18" y2="18" />
                </svg>
              </span>
            </button>
            <OrganizationSwitcher />
          </div>
          <div className="order-last basis-full px-0 lg:order-none lg:min-w-0 lg:flex-1 lg:basis-auto lg:px-5">
            <GlobalSearch orgSlug={activeOrganization.slug} />
          </div>
          <div className="flex items-center gap-3">
            <NotificationBell organizationId={activeOrganization.id} />
            <UserProfileMenu user={user} />
          </div>
        </header>
        <main
          id="main-content"
          tabIndex={-1}
          className="min-w-0 flex-1 p-[var(--page-gutter)] lg:p-6"
        >
          <Outlet />
        </main>
      </div>
    </div>
  );
}
