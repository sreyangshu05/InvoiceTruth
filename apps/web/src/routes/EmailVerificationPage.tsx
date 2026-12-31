import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router";

export function EmailVerificationPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [message, setMessage] = useState(
    token ? "Verifying your email address…" : "This verification link is missing its token.",
  );
  const [success, setSuccess] = useState(false);

  useEffect(() => {
    if (!token) return;
    window.history.replaceState({}, "", window.location.pathname);
    const controller = new AbortController();
    void fetch("/api/v1/users/email-verification/confirm", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ token }),
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("This link is invalid, expired, or already used.");
        setSuccess(true);
        setMessage("Your email address is verified. You can return to InvoiceTruth.");
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setMessage(error instanceof Error ? error.message : "Email verification failed.");
        }
      });
    return () => controller.abort();
  }, [token]);

  return (
    <main className="mx-auto flex min-h-screen max-w-xl flex-col items-center justify-center px-6 text-center">
      <h1 className="text-2xl font-bold">Email verification</h1>
      <p className="mt-3 text-sm text-[var(--color-text-secondary)]" role="status">
        {message}
      </p>
      {success && (
        <Link className="mt-6 underline" to="/">
          Return to InvoiceTruth
        </Link>
      )}
    </main>
  );
}
