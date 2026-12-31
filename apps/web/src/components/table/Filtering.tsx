// InvoiceTruth Filter Components
//
// P05-019 — Filtering, Sorting, Pagination & Query-State Management
//
// STATUS: Implemented against the existing frontend foundation.
//

export function StatusFilter({
  statuses,
  selected,
  onChange,
}: {
  statuses: string[];
  selected: string;
  onChange: (status: string) => void;
}) {
  return (
    <div className="flex items-center gap-2">
      <label
        htmlFor="status-filter"
        className="text-[11px] font-semibold uppercase text-[var(--color-text-muted)]"
      >
        Status
      </label>
      <select
        id="status-filter"
        value={selected}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
      >
        <option value="">All statuses</option>
        {statuses.map((s) => (
          <option key={s} value={s}>
            {s}
          </option>
        ))}
      </select>
    </div>
  );
}

export function DateRangeFilter({
  label,
  startDate,
  endDate,
  onChange,
}: {
  label: string;
  startDate: string;
  endDate: string;
  onChange: (field: "startDate" | "endDate", value: string) => void;
}) {
  return (
    <div className="flex items-center gap-2">
      <label
        htmlFor="start-date"
        className="text-[11px] font-semibold uppercase text-[var(--color-text-muted)]"
      >
        {label}
      </label>
      <input
        id="start-date"
        type="date"
        value={startDate}
        onChange={(e) => onChange("startDate", e.target.value)}
        className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
      />
      <span className="text-[10px] text-[var(--color-text-muted)]">to</span>
      <input
        id="end-date"
        type="date"
        value={endDate}
        onChange={(e) => onChange("endDate", e.target.value)}
        className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-1.5 text-sm text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
      />
    </div>
  );
}
