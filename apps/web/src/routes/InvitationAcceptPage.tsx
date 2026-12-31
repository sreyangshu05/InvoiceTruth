import { useEffect, useState } from "react";

import { readCsrfToken } from "@/auth";
import { useAuth } from "@/contexts/useAuth";

export function InvitationAcceptPage() {
  const { authenticated } = useAuth();
  const [token] = useState(
    () => new URLSearchParams(window.location.hash.slice(1)).get("token") ?? "",
  );
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [accepted, setAccepted] = useState(false);

  useEffect(() => {
    if (token) window.history.replaceState(null, "", window.location.pathname);
  }, [token]);

  async function accept() {
    const csrf = readCsrfToken();
    if (!csrf || !token) {
      setMessage("This invitation link is incomplete or expired.");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch("/api/v1/organizations/invitations/accept", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ token }),
      });
      if (!response.ok) {
        setMessage(
          response.status === 404
            ? "This invitation is invalid, expired, or already used."
            : "The invitation could not be accepted. Check your account and try again.",
        );
        return;
      }
      setAccepted(true);
      setMessage("Invitation accepted. The organization is now available in your workspace.");
    } catch {
      setMessage("The invitation could not be accepted. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="mx-auto max-w-xl px-[var(--page-gutter)] py-16">
      <h1 className="text-2xl font-bold">Accept organization invitation</h1>
      <p className="mt-3 text-[var(--color-text-secondary)]">
        Sign in with the verified account that received this invitation. The invitation can only be
        used once.
      </p>
      {!token ? (
        <p
          className="mt-6 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-4 text-sm text-[var(--color-text-secondary)]"
          role="status"
        >
          Open the complete invitation link you received. The secure token is part of that link.
        </p>
      ) : !authenticated ? (
        <a
          className="mt-6 inline-flex rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-[var(--color-action-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          href={`/login?next=${encodeURIComponent(`/invitations/accept#token=${token}`)}`}
        >
          Sign in to accept invitation
        </a>
      ) : accepted ? (
        <a
          className="mt-6 inline-flex rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-[var(--color-action-text)]"
          href="/"
        >
          Continue to workspace
        </a>
      ) : (
        <button
          className="mt-6 rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-[var(--color-action-text)] disabled:opacity-60"
          type="button"
          disabled={busy || !token}
          onClick={() => void accept()}
        >
          {busy ? "Accepting…" : "Accept invitation"}
        </button>
      )}
      {message && (
        <p className="mt-4 text-sm" role="status">
          {message}
        </p>
      )}
    </main>
  );
}
