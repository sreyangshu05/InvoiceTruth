import { Link, Outlet } from "react-router";

export function AppShell() {
  return (
    <div className="min-h-screen">
      <header
        className="flex items-center border-b border-[var(--color-border)] bg-[var(--color-surface)] px-[var(--page-gutter)]"
        style={{ height: "var(--header-height)" }}
      >
        <Link to="/" className="font-bold text-[var(--color-text)]">
          InvoiceTruth
        </Link>
      </header>
      <Outlet />
    </div>
  );
}
