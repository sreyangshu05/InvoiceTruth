// InvoiceTruth KPI Card
//
// P05-012 — Dashboard KPI Cards & Financial Summary Components
//
// STATUS: Implemented against the existing frontend foundation.
//
// KPI cards display metrics with clear labels, values, trends and statuses.
// Financial values use exact decimal strings; no binary floating-point.
//

import { Link } from "react-router";

export type KPIStatus = "normal" | "warning" | "blocking" | "verified";

export type TrendDirection = "up" | "down" | "neutral";

export interface KPICardProps {
  label: string;
  value: string;
  currency?: string;
  subtitle?: string;
  trend?: { direction: TrendDirection; change: string };
  status?: KPIStatus;
  href?: string;
}

const STATUS_STYLES: Record<KPIStatus, string> = {
  normal: "text-[var(--color-text-secondary)]",
  warning: "text-[var(--color-warning-text)] bg-[var(--color-warning-surface)]",
  blocking: "text-[var(--color-blocking-text)] bg-[var(--color-blocking-surface)]",
  verified: "text-[var(--color-verified-text)] bg-[var(--color-verified-surface)]",
};

const TREND_ICON: Record<TrendDirection, string> = {
  up: "▲",
  down: "▼",
  neutral: "—",
};

export function KPICard({
  label,
  value,
  currency,
  subtitle,
  trend,
  status = "normal",
  href,
}: KPICardProps) {
  const displayValue = value;

  const content = (
    <div
      className={`
        block rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5 transition-colors
        ${href ? "hover:border-[var(--color-border-control)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]" : ""}
      `}
    >
      <div className="flex flex-col gap-2">
        <div className="flex items-start gap-2">
          <p className="text-[12px] font-semibold tracking-[0.04em] uppercase text-[var(--color-text-muted)]">
            {label}
          </p>
          {status !== "normal" && (
            <span
              className={`text-[10px] font-semibold rounded-sm px-1.5 py-0.5 uppercase ${STATUS_STYLES[status]}`}
            >
              {status}
            </span>
          )}
        </div>
        <p className="text-[24px] font-bold text-[var(--color-text)] leading-tight tabular-nums">
          {displayValue}
          {currency && (
            <span className="ml-1 text-[14px] text-[var(--color-text-secondary)] font-normal">
              {currency}
            </span>
          )}
        </p>
        {subtitle && (
          <p className="text-[12px] text-[var(--color-text-muted)] leading-normal">{subtitle}</p>
        )}
        {trend && (
          <div className="flex items-center gap-1">
            <span className="text-[11px] font-medium text-[var(--color-text-muted)]">
              {TREND_ICON[trend.direction]} {trend.change}
            </span>
          </div>
        )}
      </div>
    </div>
  );

  return href ? <Link to={href}>{content}</Link> : <article>{content}</article>;
}

export interface KPIGridProps {
  cards: KPICardProps[];
}

export function KPIGrid({ cards }: KPIGridProps) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {cards.map((card) => (
        <KPICard key={card.label} {...card} />
      ))}
    </div>
  );
}
