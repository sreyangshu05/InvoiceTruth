import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";

import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";
import { PageFrame } from "@/components/layout";
import { readCsrfToken } from "@/auth";

function formatDate(value: string | null): string {
  if (!value) return "Not available";
  const date = new Date(value);
  return Number.isNaN(date.valueOf())
    ? "Not available"
    : new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
}

export function AccountPage() {
  const { orgSlug = "" } = useParams();
  const { user, signOut } = useAuth();
  const { activeOrganization, memberships, organizations, switchOrganization } = useOrganization();
  const navigate = useNavigate();
  const [busyOrganizationId, setBusyOrganizationId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [emailInput, setEmailInput] = useState("");
  const [emailNotice, setEmailNotice] = useState("");
  const [verificationUrl, setVerificationUrl] = useState<string | null>(null);
  const [emailBusy, setEmailBusy] = useState(false);

  async function requestEmailChange(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setEmailNotice("");
    setVerificationUrl(null);
    const csrf = readCsrfToken();
    if (!csrf) {
      setEmailNotice("Your session could not be verified. Reload and try again.");
      return;
    }
    setEmailBusy(true);
    try {
      const response = await fetch("/api/v1/users/me", {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ email: emailInput }),
      });
      const result = (await response.json()) as {
        detail?: string;
        verification_url?: string | null;
      };
      if (!response.ok) throw new Error(result.detail ?? "Could not start email verification.");
      setEmailNotice(result.detail ?? "Verification started.");
      setVerificationUrl(result.verification_url ?? null);
    } catch (cause) {
      setEmailNotice(
        cause instanceof Error ? cause.message : "Could not start email verification.",
      );
    } finally {
      setEmailBusy(false);
    }
  }

  async function openOrganization(organizationId: string) {
    const organization = organizations[organizationId];
    if (!organization) return;
    setError(null);
    setBusyOrganizationId(organizationId);
    try {
      if (organizationId !== activeOrganization?.id) await switchOrganization(organizationId);
      navigate(`/t/${organization.slug}/dashboard`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The workspace could not be opened.");
    } finally {
      setBusyOrganizationId(null);
    }
  }

  return (
    <PageFrame
      breadcrumb={[
        { label: activeOrganization?.name ?? orgSlug, to: `/t/${orgSlug}` },
        { label: "Account" },
      ]}
      title="Account"
      description="Your identity and organization access. Sign-in credentials are managed by your identity provider."
    >
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800"
        >
          {error}
        </p>
      )}

      <section
        className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-labelledby="account-identity-heading"
      >
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2
              id="account-identity-heading"
              className="text-base font-semibold text-[var(--color-text)]"
            >
              Identity
            </h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Profile details returned by your identity provider.
            </p>
          </div>
          <span
            className={`rounded-full px-2.5 py-1 text-xs font-medium ${user?.verification_state === "verified" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}
          >
            {user?.verification_state === "verified" ? "Verified" : "Unverified"}
          </span>
        </div>
        <dl className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
              Email
            </dt>
            <dd className="mt-1 break-all text-sm text-[var(--color-text)]">
              {user?.email ?? "Unavailable"}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
              Account status
            </dt>
            <dd className="mt-1 text-sm capitalize text-[var(--color-text)]">
              {user?.account_status ?? "Unavailable"}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
              Member since
            </dt>
            <dd className="mt-1 text-sm text-[var(--color-text)]">
              {formatDate(user?.created_at ?? null)}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium uppercase tracking-wide text-[var(--color-text-muted)]">
              Last sign-in
            </dt>
            <dd className="mt-1 text-sm text-[var(--color-text)]">
              {formatDate(user?.last_login_at ?? null)}
            </dd>
          </div>
        </dl>
        <form
          onSubmit={(event) => void requestEmailChange(event)}
          className="mt-6 grid gap-3 sm:grid-cols-[1fr_auto]"
        >
          <label className="grid gap-1 text-sm">
            Change contact email
            <input
              type="email"
              required
              maxLength={254}
              autoComplete="email"
              value={emailInput}
              onChange={(event) => setEmailInput(event.target.value)}
              className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
            />
          </label>
          <button
            type="submit"
            disabled={emailBusy || !emailInput.trim()}
            className="self-end rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-60"
          >
            {emailBusy ? "Sending…" : "Verify email"}
          </button>
          {emailNotice && (
            <p className="text-sm text-[var(--color-text-secondary)]" role="status">
              {emailNotice}
            </p>
          )}
          {verificationUrl && (
            <a className="break-all text-sm font-medium underline" href={verificationUrl}>
              Open local verification link
            </a>
          )}
        </form>
        <p className="mt-5 rounded-lg bg-[var(--color-surface-subtle)] p-3 text-sm text-[var(--color-text-secondary)]">
          Password changes, account recovery, and multi-factor authentication are handled by the
          configured identity provider.
        </p>
        <nav className="mt-4 flex flex-wrap gap-4 text-sm" aria-label="Identity security">
          <a
            className="font-medium text-[var(--color-action)] underline"
            href="/api/v1/auth/recovery"
          >
            Recover account access
          </a>
          <a className="font-medium text-[var(--color-action)] underline" href="/api/v1/auth/mfa">
            Manage multi-factor authentication
          </a>
        </nav>
      </section>

      <section
        className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-labelledby="account-workspaces-heading"
      >
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2
              id="account-workspaces-heading"
              className="text-base font-semibold text-[var(--color-text)]"
            >
              Your organizations
            </h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Access is limited to your active memberships.
            </p>
          </div>
          <button
            type="button"
            onClick={() => navigate("/organizations/new")}
            className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Create organization
          </button>
        </div>
        {memberships.length === 0 ? (
          <p className="mt-4 rounded-lg bg-[var(--color-surface-subtle)] p-4 text-sm text-[var(--color-text-secondary)]">
            You don’t have an active organization yet. Create one or accept an invitation.
          </p>
        ) : (
          <ul className="mt-4 divide-y divide-[var(--color-border)]">
            {memberships.map((membership) => {
              const organization = organizations[membership.organization_id];
              if (!organization) return null;
              const active = activeOrganization?.id === organization.id;
              return (
                <li
                  key={membership.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                >
                  <div>
                    <p className="font-medium text-[var(--color-text)]">{organization.name}</p>
                    <p className="mt-0.5 text-xs text-[var(--color-text-secondary)]">
                      {membership.role} · {membership.status}
                    </p>
                  </div>
                  <button
                    type="button"
                    disabled={active || busyOrganizationId === organization.id}
                    onClick={() => void openOrganization(organization.id)}
                    className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium disabled:cursor-default disabled:bg-[var(--color-surface-subtle)] disabled:text-[var(--color-text-muted)]"
                  >
                    {active
                      ? "Current workspace"
                      : busyOrganizationId === organization.id
                        ? "Opening…"
                        : "Open workspace"}
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section
        className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-labelledby="account-session-heading"
      >
        <div>
          <h2 id="account-session-heading" className="font-semibold text-[var(--color-text)]">
            Current session
          </h2>
          <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
            Signing out revokes this InvoiceTruth browser session.
          </p>
        </div>
        <button
          type="button"
          onClick={() =>
            void signOut()
              .then(() => navigate("/login"))
              .catch(() =>
                setError("Sign-out could not be completed. Your session is still active."),
              )
          }
          className="rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
        >
          Sign out
        </button>
      </section>
    </PageFrame>
  );
}
