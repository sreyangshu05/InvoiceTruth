import { Link } from "react-router";

export function NotFoundPage() {
  return (
    <main className="mx-auto max-w-xl px-[var(--page-gutter)] py-16">
      <h1 className="text-2xl font-bold">Page not found</h1>
      <p className="mt-3 text-[var(--color-text-secondary)]">The requested page is unavailable.</p>
      <Link to="/" className="mt-6 inline-block font-semibold text-[var(--color-action)]">
        Return home
      </Link>
    </main>
  );
}
