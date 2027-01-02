import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router";

import { readCsrfToken } from "@/auth";
import { useAuth } from "@/contexts/useAuth";

export function OrganizationOnboardingPage() {
  const { authenticated, checkSession } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [country, setCountry] = useState("");
  const [timezone, setTimezone] = useState("");
  const [defaultCurrency, setDefaultCurrency] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function createOrganization(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const csrf = readCsrfToken();
    if (!csrf) {
      setError("Your session could not be verified. Sign in again and retry.");
      return;
    }
    setBusy(true);
    try {
      const response = await fetch("/api/v1/organizations", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({
          name,
          slug,
          country: country || null,
          timezone: timezone || null,
          default_currency: defaultCurrency || null,
        }),
      });
      if (response.status === 409) {
        setError("That organization address is already in use. Choose another.");
        return;
      }
      if (!response.ok) {
        const problem = (await response.json().catch(() => null)) as
          | { code?: string; traceId?: string }
          | null;
        if (problem?.code === "csrf_validation_failed") {
          setError("Your sign-in could not be verified. Reload the page and try again.");
          return;
        }
        if (problem?.code === "authentication_required") {
          setError("Your sign-in has expired. Sign in again, then retry.");
          return;
        }
        setError("The organization could not be created. Check your account and try again.");
        return;
      }
      const result = (await response.json()) as {
        organization: { slug: string };
      };
      await checkSession();
      navigate(`/t/${encodeURIComponent(result.organization.slug)}/dashboard`);
    } catch {
      setError("The organization could not be created. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="min-h-screen bg-[var(--color-canvas)] px-5 py-12 sm:px-8">
      <div className="mx-auto max-w-2xl">
        <a href="/" className="text-lg font-bold tracking-tight text-[var(--color-text)]">
          InvoiceTruth
        </a>
        <section className="mt-6 rounded-2xl border border-[var(--color-border)] bg-[var(--color-surface)] p-6 shadow-sm sm:p-8">
          <p className="text-xs font-semibold uppercase tracking-[0.14em] text-[var(--color-text-muted)]">
            Workspace setup
          </p>
          <h1 className="mt-2 text-2xl font-bold tracking-tight text-[var(--color-text)]">
            Set up your organization
          </h1>
          <p className="mt-3 text-sm leading-6 text-[var(--color-text-secondary)]">
            Your verified account becomes the initial organization owner. You can invite teammates
            and assign access after setup.
          </p>
          {!authenticated ? (
            <a className="mt-6 inline-flex underline" href="/login?next=%2Forganizations%2Fnew">
              Sign in to continue
            </a>
          ) : (
            <form className="mt-6 grid gap-4" onSubmit={(event) => void createOrganization(event)}>
              <label className="grid gap-1 text-sm">
                Business name
                <input
                  className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2.5"
                  autoComplete="organization"
                  maxLength={255}
                  minLength={1}
                  required
                  value={name}
                  onChange={(event) => {
                    const nextName = event.target.value;
                    setName(nextName);
                    setSlug(
                      nextName
                        .toLowerCase()
                        .trim()
                        .replace(/[^a-z0-9]+/g, "-")
                        .replace(/^-|-$/g, ""),
                    );
                  }}
                />
              </label>
              <label className="grid gap-1 text-sm">
                Organization address
                <input
                  className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2.5"
                  autoComplete="off"
                  maxLength={100}
                  minLength={2}
                  pattern="[a-z0-9-]+"
                  required
                  value={slug}
                  onChange={(event) => setSlug(event.target.value.toLowerCase())}
                />
              </label>
              <div className="grid gap-4 sm:grid-cols-3">
                <label className="grid gap-1 text-sm">
                  Country code{" "}
                  <span className="text-xs text-[var(--color-text-muted)]">
                    Optional · ISO 2-letter
                  </span>
                  <input
                    className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2.5 uppercase"
                    autoComplete="country"
                    maxLength={2}
                    minLength={2}
                    placeholder="IN"
                    value={country}
                    onChange={(event) => setCountry(event.target.value.toUpperCase())}
                  />
                </label>
                <label className="grid gap-1 text-sm">
                  Time zone{" "}
                  <span className="text-xs text-[var(--color-text-muted)]">Optional · IANA</span>
                  <input
                    className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2.5"
                    autoComplete="off"
                    maxLength={64}
                    placeholder="Asia/Kolkata"
                    value={timezone}
                    onChange={(event) => setTimezone(event.target.value)}
                  />
                </label>
                <label className="grid gap-1 text-sm">
                  Default currency{" "}
                  <span className="text-xs text-[var(--color-text-muted)]">
                    Optional · ISO 3-letter
                  </span>
                  <input
                    className="rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2.5 uppercase"
                    autoComplete="off"
                    maxLength={3}
                    minLength={3}
                    placeholder="INR"
                    value={defaultCurrency}
                    onChange={(event) => setDefaultCurrency(event.target.value.toUpperCase())}
                  />
                </label>
              </div>
              <button
                className="mt-2 w-fit rounded-lg bg-[var(--color-action)] px-5 py-2.5 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] disabled:opacity-60"
                disabled={busy}
                type="submit"
              >
                {busy ? "Creating…" : "Create organization"}
              </button>
              {error && (
                <p role="alert" className="text-sm text-red-700">
                  {error}
                </p>
              )}
            </form>
          )}
        </section>
      </div>
    </main>
  );
}
