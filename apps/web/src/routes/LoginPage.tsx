import { Link, useSearchParams } from "react-router";

import { env } from "@/lib/env";

export function LoginPage() {
  const [searchParams] = useSearchParams();
  const requestedNext = searchParams.get("next") ?? "/";
  const next =
    requestedNext.startsWith("/") && !requestedNext.startsWith("//") ? requestedNext : "/";
  const apiBaseUrl = env.apiBaseUrl.replace(/\/$/, "");
  const loginUrl = `${apiBaseUrl}/api/v1/auth/oidc/login?next=${encodeURIComponent(next)}`;

  return (
    <main className="flex min-h-screen items-center justify-center bg-[var(--color-canvas)] px-5 py-12">
      <div className="w-full max-w-md">
        <Link to="/" className="text-lg font-bold tracking-tight text-[var(--color-text)]">
          InvoiceTruth
        </Link>
        <section className="mt-6 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[var(--color-text-muted)]">
            Secure sign-in
          </p>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-[var(--color-text)]">
            Continue to your workspace
          </h1>
          <p className="mt-3 text-sm leading-6 text-[var(--color-text-secondary)]">
            Sign in with your organization’s identity provider. InvoiceTruth does not store your
            password.
          </p>
          <a
            href={loginUrl}
            className="mt-6 flex w-full items-center justify-center rounded-lg bg-[var(--color-action)] px-4 py-3 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Continue with your organization
          </a>
          <div className="mt-5 rounded-lg bg-[var(--color-surface-subtle)] p-3 text-xs leading-5 text-[var(--color-text-secondary)]">
            New here? Your identity provider creates your InvoiceTruth account after a successful
            verified sign-in. Password recovery and MFA are managed by that provider.
          </div>
          <p className="mt-5 text-center text-sm text-[var(--color-text-secondary)]">
            Need a workspace?{" "}
            <Link
              className="font-medium text-[var(--color-action)] underline"
              to="/organizations/new"
            >
              Create an organization
            </Link>
          </p>
          <nav className="mt-4 flex justify-center gap-5 text-sm" aria-label="Sign-in help">
            <a className="underline" href={`${apiBaseUrl}/api/v1/auth/recovery`}>
              Recover account access
            </a>
            <a className="underline" href={`${apiBaseUrl}/api/v1/auth/mfa`}>
              Manage MFA
            </a>
          </nav>
        </section>
        <Link
          className="mt-5 block text-center text-sm text-[var(--color-text-secondary)] underline"
          to="/"
        >
          Back to home
        </Link>
      </div>
    </main>
  );
}
