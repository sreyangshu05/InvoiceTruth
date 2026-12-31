// InvoiceTruth Financial Cell Component
//
// P05-018 — Reusable Data Table & Financial Records Presentation System
//
// STATUS: Implemented against the existing frontend foundation.
//

export function FinancialCell({ value, currency }: { value: string; currency?: string }) {
  return (
    <span className="tabular-nums text-sm text-[var(--color-text)]">
      {currency ? `${currency} ${value}` : value}
    </span>
  );
}

export function StatusBadge({
  status,
}: {
  status: "normal" | "warning" | "blocking" | "verified";
}) {
  const styles: Record<string, string> = {
    normal: "text-[var(--color-text-secondary)]",
    warning: "text-[var(--color-warning-text)] bg-[var(--color-warning-surface)]",
    blocking: "text-[var(--color-blocking-text)] bg-[var(--color-blocking-surface)]",
    verified: "text-[var(--color-verified-text)] bg-[var(--color-verified-surface)]",
  };
  return (
    <span
      className={`text-[10px] font-semibold rounded-sm px-1.5 py-0.5 uppercase ${styles[status]}`}
    >
      {status}
    </span>
  );
}
