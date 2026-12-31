import { Link } from "react-router";

import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";

export function HomePage() {
  const { authenticated, loading: authLoading, user } = useAuth();
  const { memberships, organizations, loading: orgLoading, error } = useOrganization();

  if (authLoading || (authenticated && orgLoading)) {
    return (
      <main className="mx-auto flex min-h-screen max-w-5xl items-center px-6" role="status">
        Loading your account…
      </main>
    );
  }

  const activeMemberships = memberships.filter(
    (membership) => organizations[membership.organization_id],
  );

  return (
    <main className="min-h-screen bg-[var(--color-canvas)] px-5 py-10 sm:px-8 lg:py-16">
      <div className="mx-auto max-w-5xl">
        <header className="flex flex-wrap items-center justify-between gap-4">
          <Link to="/" className="text-lg font-bold tracking-tight text-[var(--color-text)]">
            InvoiceTruth
          </Link>
          {authenticated ? (
            <span className="rounded-full border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm text-[var(--color-text-secondary)]">
              {user?.email}
            </span>
          ) : (
            <Link
              to="/login"
              className="rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)]"
            >
              Sign in
            </Link>
          )}
        </header>

        <section className="mt-14 max-w-3xl">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[var(--color-text-muted)]">
            Financial operations workspace
          </p>
          <h1 className="mt-3 text-3xl font-bold tracking-tight text-[var(--color-text)] sm:text-4xl">
            {authenticated
              ? "Choose your organization"
              : "Keep financial evidence connected and reviewable."}
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-[var(--color-text-secondary)]">
            {authenticated
              ? "Open an organization you belong to, or set up a new workspace. Each workspace keeps its members and records isolated."
              : "Sign in through your organization’s identity provider. InvoiceTruth uses organization-scoped access for documents, reviews, and reconciliation work."}
          </p>
        </section>

        {!authenticated ? (
          <section className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/login"
              className="rounded-lg bg-[var(--color-action)] px-5 py-3 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)]"
            >
              Continue with your organization
            </Link>
            <Link
              to="/organizations/new"
              className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-5 py-3 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)]"
            >
              Create an organization
            </Link>
          </section>
        ) : (
          <section className="mt-10" aria-labelledby="workspace-list-heading">
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div>
                <h2
                  id="workspace-list-heading"
                  className="text-lg font-semibold text-[var(--color-text)]"
                >
                  Your organizations
                </h2>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                  Only active memberships are shown.
                </p>
              </div>
              <Link
                to="/organizations/new"
                className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-2 text-sm font-medium hover:bg-[var(--color-surface-subtle)]"
              >
                Create organization
              </Link>
            </div>
            {error && (
              <p
                className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"
                role="alert"
              >
                {error}
              </p>
            )}
            {activeMemberships.length === 0 ? (
              <div className="mt-4 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6">
                <h3 className="font-semibold text-[var(--color-text)]">
                  No organization access yet
                </h3>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                  Create a workspace, or open the full invitation link sent to this verified
                  account. Invitation links include a private token and cannot be entered from this
                  page.
                </p>
              </div>
            ) : (
              <ul className="mt-4 grid gap-4 sm:grid-cols-2">
                {activeMemberships.map((membership) => {
                  const organization = organizations[membership.organization_id];
                  if (!organization) return null;
                  return (
                    <li
                      key={membership.id}
                      className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5 shadow-sm"
                    >
                      <p className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
                        {membership.role}
                      </p>
                      <h3 className="mt-2 text-lg font-semibold text-[var(--color-text)]">
                        {organization.name}
                      </h3>
                      <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                        {organization.slug}
                      </p>
                      <Link
                        to={`/t/${encodeURIComponent(organization.slug)}/dashboard`}
                        className="mt-5 inline-flex rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)]"
                      >
                        Open workspace
                      </Link>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        )}
        <footer className="mt-14 border-t border-[var(--color-border)] pt-4 text-xs text-[var(--color-text-muted)]">
          Local development workspace · Identity is managed by your organization.
        </footer>
      </div>
    </main>
  );
}
