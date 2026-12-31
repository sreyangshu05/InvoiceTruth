import { useEffect, useState, type ReactNode } from "react";

type Summary = {
  metrics: Record<string, number | string | Record<string, string> | null>;
};

function MetricCard({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section
      className="min-h-48 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
      aria-label={title}
    >
      <h2 className="font-semibold text-[var(--color-text)]">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

function useDashboardSummary(organizationId: string, periodStart: string, periodEnd: string) {
  const [snapshot, setSnapshot] = useState<{
    key: string;
    data: Summary | null;
    error: string | null;
  } | null>(null);
  const key = `${organizationId}:${periodStart}:${periodEnd}`;
  useEffect(() => {
    if (!organizationId || !periodStart || !periodEnd) return;
    const controller = new AbortController();
    const query = new URLSearchParams({ period_start: periodStart, period_end: periodEnd });
    fetch(`/api/v1/organizations/${organizationId}/dashboard/summary?${query}`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Dashboard measures could not be loaded.");
        return (await response.json()) as Summary;
      })
      .then((data) => setSnapshot({ key, data, error: null }))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setSnapshot({
            key,
            data: null,
            error:
              cause instanceof Error ? cause.message : "Dashboard measures could not be loaded.",
          });
        }
      });
    return () => controller.abort();
  }, [key, organizationId, periodStart, periodEnd]);
  return snapshot?.key === key ? snapshot : null;
}

function measure(value: number | string | Record<string, string> | null | undefined) {
  return value === null || value === undefined ? "Unavailable for your role" : String(value);
}

function CountBars({
  items,
  label,
}: {
  items: [string, number | string | Record<string, string> | null | undefined][];
  label: string;
}) {
  const maximum = Math.max(1, ...items.map(([, value]) => (typeof value === "number" ? value : 0)));
  return (
    <ul className="space-y-3" aria-label={label}>
      {items.map(([itemLabel, value]) => (
        <li key={itemLabel}>
          <div className="mb-1 flex justify-between gap-2 text-sm">
            <span>{itemLabel}</span>
            <span className="font-semibold tabular-nums">{measure(value)}</span>
          </div>
          <div
            className="h-2 overflow-hidden rounded-full bg-[var(--color-surface-subtle)]"
            role="img"
            aria-label={`${itemLabel}: ${measure(value)}`}
          >
            <div
              className="h-full rounded-full bg-[var(--color-action)]"
              style={{ width: `${typeof value === "number" ? (value / maximum) * 100 : 0}%` }}
            />
          </div>
        </li>
      ))}
    </ul>
  );
}

export function ReconciliationStatusChart({
  organizationId,
  periodStart,
  periodEnd,
}: {
  organizationId: string;
  periodStart: string;
  periodEnd: string;
}) {
  const snapshot = useDashboardSummary(organizationId, periodStart, periodEnd);
  const items: [string, number | string | Record<string, string> | null | undefined][] = [
    ["Unmatched bank transactions", snapshot?.data?.metrics.unmatched_bank_transactions],
    ["Unresolved exceptions", snapshot?.data?.metrics.reconciliation_exceptions],
  ];
  return (
    <MetricCard title="Reconciliation">
      {snapshot?.data ? (
        <CountBars items={items} label="Current reconciliation counts" />
      ) : (
        <p className="text-sm text-[var(--color-text-secondary)]">
          {snapshot?.error ?? "Loading reconciliation totals…"}
        </p>
      )}
    </MetricCard>
  );
}

type TrendPoint = { day: string; currency: string; amount: string };

export function FinancialTrendChart({
  organizationId,
  periodStart,
  periodEnd,
}: {
  organizationId: string;
  periodStart: string;
  periodEnd: string;
}) {
  const [snapshot, setSnapshot] = useState<{
    key: string;
    items: TrendPoint[];
    error: string | null;
  } | null>(null);
  const key = `${organizationId}:${periodStart}:${periodEnd}`;
  useEffect(() => {
    if (!organizationId || !periodStart || !periodEnd) return;
    const controller = new AbortController();
    const query = new URLSearchParams({ period_start: periodStart, period_end: periodEnd });
    fetch(`/api/v1/organizations/${organizationId}/dashboard/metrics/payment-trend?${query}`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Payment trends could not be loaded.");
        return (await response.json()) as { items: TrendPoint[] };
      })
      .then((data) => setSnapshot({ key, items: data.items, error: null }))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setSnapshot({
            key,
            items: [],
            error: cause instanceof Error ? cause.message : "Payment trends could not be loaded.",
          });
        }
      });
    return () => controller.abort();
  }, [key, organizationId, periodStart, periodEnd]);

  const current = snapshot?.key === key ? snapshot : null;
  const grouped = new Map<string, TrendPoint[]>();
  for (const item of current?.items ?? []) {
    const points = grouped.get(item.currency) ?? [];
    points.push(item);
    grouped.set(item.currency, points);
  }
  return (
    <MetricCard title="Financial trends">
      <p className="text-sm text-[var(--color-text-secondary)]">
        Recorded payments by day, {periodStart} through {periodEnd} (UTC)
      </p>
      {grouped.size ? (
        <div className="mt-3 space-y-4">
          {[...grouped.entries()].map(([currency, points]) => {
            const amounts = points.map((point) => Number(point.amount));
            const maximum = Math.max(...amounts, 0);
            return (
              <section key={currency} aria-label={`${currency} daily payments`}>
                <h3 className="mb-2 text-sm font-semibold">{currency}</h3>
                <ul className="space-y-2">
                  {points.map((point) => {
                    const amount = Number(point.amount);
                    const width =
                      maximum > 0 && Number.isFinite(amount) ? (amount / maximum) * 100 : 0;
                    return (
                      <li
                        key={`${currency}:${point.day}`}
                        className="grid grid-cols-[5.5rem_1fr_auto] items-center gap-2 text-xs"
                      >
                        <span>{point.day}</span>
                        <div
                          className="h-2 overflow-hidden rounded-full bg-[var(--color-surface-subtle)]"
                          role="img"
                          aria-label={`${currency} ${point.amount} on ${point.day}`}
                        >
                          <div
                            className="h-full rounded-full bg-[var(--color-action)]"
                            style={{ width: `${width}%` }}
                          />
                        </div>
                        <span className="font-medium tabular-nums">{point.amount}</span>
                      </li>
                    );
                  })}
                </ul>
              </section>
            );
          })}
        </div>
      ) : (
        <p className="mt-3 text-sm text-[var(--color-text-secondary)]">
          {current?.error ??
            (current ? "No payment records in this period." : "Loading payment trends…")}
        </p>
      )}
    </MetricCard>
  );
}

export function OutstandingWorkChart({
  organizationId,
  orgSlug,
  periodStart,
  periodEnd,
}: {
  organizationId: string;
  orgSlug: string;
  periodStart: string;
  periodEnd: string;
}) {
  const snapshot = useDashboardSummary(organizationId, periodStart, periodEnd);
  const items: [string, number | string | Record<string, string> | null | undefined][] = [
    ["My tasks", snapshot?.data?.metrics.assigned_tasks],
    ["Overdue tasks", snapshot?.data?.metrics.overdue_tasks],
    ["Open obligations", snapshot?.data?.metrics.open_obligations],
    ["Overdue obligations", snapshot?.data?.metrics.overdue_obligations],
  ];
  return (
    <MetricCard title="Outstanding work">
      {snapshot?.data ? (
        <CountBars items={items} label="Outstanding work counts" />
      ) : (
        <p className="text-sm text-[var(--color-text-secondary)]">
          {snapshot?.error ?? "Loading outstanding work…"}
        </p>
      )}
      <a
        className="mt-4 inline-block text-sm font-medium text-[var(--color-action)] underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
        href={`/t/${orgSlug}/workflows?tab=tasks`}
      >
        Review assigned tasks
      </a>
    </MetricCard>
  );
}
