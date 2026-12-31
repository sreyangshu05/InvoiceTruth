// InvoiceTruth Data Table Component
//
// P05-018 — Reusable Data Table & Financial Records Presentation System
//
// STATUS: Implemented against the existing frontend foundation.
//
// A reusable table foundation for future InvoiceTruth modules. No data is
// hardcoded; all content comes from props.
//

export type TableColumn = {
  key: string;
  label: string;
  align?: "left" | "right" | "center";
  format?: (value: unknown) => string;
};

export type TableRow = {
  id: string;
  values: Record<string, unknown>;
  actions?: React.ReactNode;
};

interface DataTableProps {
  columns: TableColumn[];
  rows: TableRow[];
  emptyMessage?: string;
}

export function DataTable({ columns, rows, emptyMessage = "No records found." }: DataTableProps) {
  if (rows.length === 0) {
    return (
      <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-center">
        <p className="text-[var(--color-text-secondary)]">{emptyMessage}</p>
      </div>
    );
  }

  return (
    <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] overflow-hidden">
      <table className="w-full text-left border-collapse">
        <thead>
          <tr className="border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)]">
            {columns.map((col) => (
              <th
                key={col.key}
                className="px-4 py-3 text-[11px] font-semibold uppercase text-[var(--color-text-muted)]"
                style={{ textAlign: col.align }}
              >
                {col.label}
              </th>
            ))}
            <th className="px-4 py-3" />
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--color-border)]">
          {rows.map((row) => (
            <tr key={row.id} className="hover:bg-[var(--color-surface-subtle)] transition-colors">
              {columns.map((col) => {
                const value = row.values[col.key];
                const display = col.format ? col.format(value) : String(value);
                return (
                  <td
                    key={col.key}
                    className="px-4 py-3 text-sm text-[var(--color-text)]"
                    style={{ textAlign: col.align }}
                  >
                    {display}
                  </td>
                );
              })}
              <td className="px-4 py-3">{row.actions}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
