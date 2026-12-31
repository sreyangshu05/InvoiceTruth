// PayMatch Dashboard Page
//
// P11-032 — PayMatch Dashboard & Financial Overview
//
// STATUS: Implemented using CSS variable design system (like DashboardPage.tsx)

import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router";

import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate, formatRelativeTime } from "@/lib/format";
import { KPICard } from "@/components/dashboard/KPICard";
import { PageFrame } from "@/components/layout";
import { useOrganization } from "@/contexts/useOrganization";
import { Button } from "@/components/ui/Button";
import { LoadingState } from "@/components/LoadingState";
import { IconDocuments, IconRefreshCw } from "@/components/icons";

type KPIData = {
  total_obligations: number;
  open_obligations: number;
  overdue_obligations: number;
  total_outstanding_amount: string;
  total_payments_this_month: number;
  total_payment_amount_this_month: string;
  pending_reconciliation_count: number;
  unidentified_transactions_count: number;
  settlement_pending_count: number;
  exceptions_count: number;
  period_start: string;
  period_end: string;
};

type Obligation = {
  id: string;
  obligation_number: string;
  counterparty_name: string;
  currency: string;
  outstanding_amount: string;
  due_date: string | null;
  status: string;
  created_at: string;
};

type Payment = {
  id: string;
  payment_number: string;
  payer_entity_id: string | null;
  payee_entity_id: string | null;
  currency: string;
  amount: string;
  payment_method: string;
  payment_date: string;
  status: string;
  created_at: string;
};

type BankStatement = {
  id: string;
  financial_account_id: string;
  statement_period_start: string;
  statement_period_end: string;
  opening_balance: string;
  closing_balance: string;
  currency: string;
  import_status: string;
  import_started_at: string | null;
  import_completed_at: string | null;
  import_error: string | null;
  transaction_count: number;
  created_at: string;
};

type ReconciliationSession = {
  id: string;
  financial_account_id: string;
  statement_period_start: string;
  statement_period_end: string;
  status: string;
  total_transactions: number;
  matched_count: number;
  partial_count: number;
  unmatched_count: number;
  exception_count: number;
  created_at: string;
};

type DashboardData = {
  kpis: KPIData;
  recent_obligations: Obligation[];
  recent_payments: Payment[];
  recent_bank_statements: BankStatement[];
  upcoming_due_obligations: Obligation[];
  reconciliation_sessions: ReconciliationSession[];
};

export function PayMatchDashboardPage() {
  const { orgSlug } = useParams<{ orgSlug: string }>();
  useOrganization();
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<
    Array<{ id: number; message: string; type: "success" | "error" }>
  >([]);

  const addToast = (message: string, type: "success" | "error" = "success") => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000);
  };

  const fetchData = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setLoading(true);
      const response = await apiClient.get<DashboardData>(`/payments/dashboard`);
      setData(response.data);
      setError(null);
    } catch (err) {
      setError("Failed to load dashboard data");
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [orgSlug]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const handleRefresh = () => {
    fetchData();
    addToast("Dashboard refreshed", "success");
  };

  if (!orgSlug) {
    return <LoadingState label="Loading organization..." />;
  }

  const kpis = data?.kpis;

  const statusColors: Record<string, string> = {
    open: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
    partially_paid: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    paid: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
    overdue: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
    disputed: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
    completed: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
    pending_verification: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    verified: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
    pending: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
    running: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    failed: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
  };

  const paymentStatusColors: Record<string, string> = {
    draft: "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]",
    pending_approval: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
    approved: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    initiated: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    processing: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    authorized: "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]",
    settled: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
    partially_settled: "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]",
    failed: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
    cancelled: "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]",
    reversed: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
    refunded: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
  };

  if (loading) {
    return <LoadingState label="Loading dashboard..." />;
  }

  if (error) {
    return (
      <div className="min-h-screen bg-[var(--color-canvas)] flex items-center justify-center p-[var(--page-gutter)]">
        <div className="text-center">
          <svg
            className="w-12 h-12 text-[var(--color-blocking-text)] mx-auto mb-4"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <circle cx="12" cy="12" r="10" />
            <line x1="12" y1="8" x2="12" y2="12" />
            <line x1="12" y1="16" x2="12.01" y2="16" />
          </svg>
          <h2 className="text-xl font-semibold text-[var(--color-text)]">
            Failed to load dashboard
          </h2>
          <p className="text-[var(--color-text-secondary)] mt-2">{error}</p>
          <Button onClick={fetchData} className="mt-4">
            <svg
              className="w-4 h-4 mr-2 animate-spin"
              xmlns="http://www.w3.org/2000/svg"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M21 12a9 9 0 1 1-6.219-8.56" />
            </svg>
            Retry
          </Button>
        </div>
      </div>
    );
  }

  return (
    <PageFrame title="PayMatch Dashboard" description="Financial reconciliation overview">
      <div className="p-[var(--page-gutter)] bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <div className="max-w-[1400px] mx-auto">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 mb-6">
            <div className="flex items-center gap-3">
              <Button variant="outline" onClick={handleRefresh} disabled={loading}>
                <svg
                  className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`}
                  xmlns="http://www.w3.org/2000/svg"
                  viewBox="0 0 24 24"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                </svg>
                Refresh
              </Button>
            </div>
          </div>

          {/* KPI Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <KPICard
              label="Total Obligations"
              value={String(kpis?.total_obligations ?? 0)}
              trend={{ direction: "neutral", change: `${kpis?.open_obligations ?? 0} Open` }}
              href={`/t/${orgSlug}/payments/obligations`}
            />
            <KPICard
              label="Total Outstanding"
              value={formatCurrency(kpis?.total_outstanding_amount ?? "0", "USD")}
              trend={{ direction: "down", change: `${kpis?.overdue_obligations ?? 0} Overdue` }}
              status="blocking"
              href={`/t/${orgSlug}/payments/obligations?overdue_only=true`}
            />
            <KPICard
              label="Payments This Month"
              value={String(kpis?.total_payments_this_month ?? 0)}
              trend={{
                direction: "up",
                change: formatCurrency(kpis?.total_payment_amount_this_month ?? "0", "USD"),
              }}
              status="verified"
              href={`/t/${orgSlug}/payments/records`}
            />
            <KPICard
              label="Pending Reconciliation"
              value={String(kpis?.pending_reconciliation_count ?? 0)}
              trend={{
                direction: "neutral",
                change: `${kpis?.unidentified_transactions_count ?? 0} Unidentified`,
              }}
              status="warning"
              href={`/t/${orgSlug}/payments/reconciliation`}
            />
          </div>

          {/* Secondary KPIs */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            <KPICard
              label="Settlement Pending"
              value={String(kpis?.settlement_pending_count ?? 0)}
              trend={{ direction: "neutral", change: "Pending" }}
              href={`/t/${orgSlug}/payments/records`}
            />
            <KPICard
              label="Exceptions"
              value={String(kpis?.exceptions_count ?? 0)}
              trend={{ direction: "up", change: "Review" }}
              status="blocking"
              href={`/t/${orgSlug}/payments/reconciliation`}
            />
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-[var(--radius-md)] bg-[var(--color-action)]/10 flex items-center justify-center">
                    <IconRefreshCw className="w-5 h-5 text-[var(--color-action)]" />
                  </div>
                  <div>
                    <p className="text-sm text-[var(--color-text-muted)]">Period</p>
                    <p className="text-lg font-semibold text-[var(--color-text)]">
                      {kpis?.period_start ? formatDate(kpis.period_start) : "—"} –{" "}
                      {kpis?.period_end ? formatDate(kpis.period_end) : "—"}
                    </p>
                  </div>
                </div>
              </div>
            </div>
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-5">
              <div className="flex items-center justify-between gap-3">
                <Button variant="outline" onClick={handleRefresh} disabled={loading}>
                  <svg
                    className={`w-4 h-4 mr-2 ${loading ? "animate-spin" : ""}`}
                    xmlns="http://www.w3.org/2000/svg"
                    viewBox="0 0 24 24"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                  </svg>
                  Refresh
                </Button>
                <div className="flex gap-2">
                  <Button
                    onClick={() =>
                      (window.location.href = `/t/${orgSlug}/payments/obligations/new`)
                    }
                  >
                    <svg
                      className="w-4 h-4 mr-2"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <line x1="12" y1="5" x2="12" y2="19" />
                      <line x1="5" y1="12" x2="19" y2="12" />
                    </svg>
                    New Obligation
                  </Button>
                  <Button
                    onClick={() => (window.location.href = `/t/${orgSlug}/payments/records/new`)}
                  >
                    <svg
                      className="w-4 h-4 mr-2"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <line x1="12" y1="5" x2="12" y2="19" />
                      <line x1="5" y1="12" x2="19" y2="12" />
                    </svg>
                    New Payment
                  </Button>
                </div>
              </div>
            </div>
          </div>

          {/* Tables Grid */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Recent Obligations */}
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
              <div className="px-5 py-4 border-b border-[var(--color-border)] flex items-center justify-between">
                <h2 className="text-lg font-semibold text-[var(--color-text)]">
                  Recent Obligations
                </h2>
                <a
                  href={`/t/${orgSlug}/payments/obligations`}
                  className="text-sm text-[var(--color-action)] hover:text-[var(--color-action-hover)] flex items-center gap-1"
                >
                  View all
                  <svg
                    className="w-4 h-4"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </a>
              </div>
              <div className="divide-y divide-[var(--color-border)]">
                {data?.recent_obligations.slice(0, 5).map((obl) => (
                  <a
                    key={obl.id}
                    href={`/t/${orgSlug}/payments/obligations/${obl.id}`}
                    className="flex items-center justify-between px-5 py-4 hover:bg-[var(--color-surface-subtle)] transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-[var(--radius-md)] bg-[var(--color-warning-surface)] flex items-center justify-center">
                        <IconDocuments className="w-4 h-4 text-[var(--color-warning-text)]" />
                      </div>
                      <div>
                        <p className="font-medium text-[var(--color-text)]">
                          {obl.obligation_number}
                        </p>
                        <p className="text-sm text-[var(--color-text-secondary)]">
                          {obl.counterparty_name || "Unknown counterparty"}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-[var(--color-text)]">
                        {formatCurrency(obl.outstanding_amount, obl.currency)}
                      </p>
                      <div className="flex items-center justify-end gap-2 mt-1">
                        <span
                          className={`px-2 py-0.5 text-xs rounded-full ${statusColors[obl.status] || "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"}`}
                        >
                          {obl.status.replace("_", " ")}
                        </span>
                        {obl.due_date && (
                          <span
                            className={`px-2 py-0.5 text-xs rounded-full ${
                              new Date(obl.due_date) < new Date() && obl.status !== "paid"
                                ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]"
                                : "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]"
                            }`}
                          >
                            Due {formatRelativeTime(obl.due_date)}
                          </span>
                        )}
                      </div>
                    </div>
                  </a>
                ))}
                {!data?.recent_obligations.length && (
                  <div className="px-5 py-8 text-center text-[var(--color-text-muted)]">
                    No obligations yet.{" "}
                    <a
                      href={`/t/${orgSlug}/payments/obligations/new`}
                      className="text-[var(--color-action)] hover:underline"
                    >
                      Create one
                    </a>
                  </div>
                )}
              </div>
            </div>

            {/* Recent Payments */}
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
              <div className="px-5 py-4 border-b border-[var(--color-border)] flex items-center justify-between">
                <h2 className="text-lg font-semibold text-[var(--color-text)]">Recent Payments</h2>
                <a
                  href={`/t/${orgSlug}/payments/records`}
                  className="text-sm text-[var(--color-action)] hover:text-[var(--color-action-hover)] flex items-center gap-1"
                >
                  View all
                  <svg
                    className="w-4 h-4"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </a>
              </div>
              <div className="divide-y divide-[var(--color-border)]">
                {data?.recent_payments.slice(0, 5).map((pay) => (
                  <a
                    key={pay.id}
                    href={`/t/${orgSlug}/payments/records/${pay.id}`}
                    className="flex items-center justify-between px-5 py-4 hover:bg-[var(--color-surface-subtle)] transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-[var(--radius-md)] bg-[var(--color-verified-surface)]/10 flex items-center justify-center">
                        <svg
                          className="w-4 h-4 text-[var(--color-verified-text)]"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <rect x="1" y="4" width="22" height="16" rx="2" ry="2" />
                          <line x1="1" y1="10" x2="23" y2="10" />
                        </svg>
                      </div>
                      <div>
                        <p className="font-medium text-[var(--color-text)]">{pay.payment_number}</p>
                        <p className="text-sm text-[var(--color-text-secondary)]">
                          {pay.payment_method.replace("_", " ")}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-[var(--color-text)]">
                        {formatCurrency(pay.amount, pay.currency)}
                      </p>
                      <span
                        className={`px-2 py-0.5 text-xs rounded-full ${paymentStatusColors[pay.status] || "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"}`}
                      >
                        {pay.status.replace("_", " ")}
                      </span>
                    </div>
                  </a>
                ))}
                {!data?.recent_payments.length && (
                  <div className="px-5 py-8 text-center text-[var(--color-text-secondary)]">
                    No payments yet.{" "}
                    <a
                      href={`/t/${orgSlug}/payments/records/new`}
                      className="text-[var(--color-action)] hover:underline"
                    >
                      Create one
                    </a>
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Second row of tables */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Upcoming Due Obligations */}
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
              <div className="px-5 py-4 border-b border-[var(--color-border)] flex items-center justify-between">
                <h2 className="text-lg font-semibold text-[var(--color-text)]">
                  Upcoming Due (30 Days)
                </h2>
                <a
                  href={`/t/${orgSlug}/payments/obligations?overdue=false`}
                  className="text-sm text-[var(--color-action)] hover:text-[var(--color-action-hover)] flex items-center gap-1"
                >
                  View all
                  <svg
                    className="w-4 h-4"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </a>
              </div>
              <div className="divide-y divide-[var(--color-border)]">
                {data?.upcoming_due_obligations.slice(0, 5).map((obl) => (
                  <a
                    key={obl.id}
                    href={`/t/${orgSlug}/payments/obligations/${obl.id}`}
                    className="flex items-center justify-between px-5 py-4 hover:bg-[var(--color-surface-subtle)] transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-[var(--radius-md)] bg-[var(--color-warning-surface)] flex items-center justify-center">
                        <svg
                          className="w-4 h-4 text-[var(--color-warning-text)]"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                          <polyline points="14 2 14 8 20 8" />
                        </svg>
                      </div>
                      <div>
                        <p className="font-medium text-[var(--color-text)]">
                          {obl.obligation_number}
                        </p>
                        <p className="text-sm text-[var(--color-text-secondary)]">
                          {obl.counterparty_name || "Unknown counterparty"}
                        </p>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="font-semibold text-[var(--color-text)]">
                        {formatCurrency(obl.outstanding_amount, obl.currency)}
                      </p>
                      {obl.due_date && (
                        <span
                          className={`px-2 py-0.5 text-xs rounded-full ${
                            new Date(obl.due_date) < new Date()
                              ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]"
                              : "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]"
                          }`}
                        >
                          Due {formatDate(obl.due_date)}
                        </span>
                      )}
                    </div>
                  </a>
                ))}
                {!data?.upcoming_due_obligations.length && (
                  <div className="px-5 py-8 text-center text-[var(--color-text-muted)]">
                    No upcoming due obligations
                  </div>
                )}
              </div>
            </div>

            {/* Reconciliation Sessions */}
            <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)]">
              <div className="px-5 py-4 border-b border-[var(--color-border)] flex items-center justify-between">
                <h2 className="text-lg font-semibold text-[var(--color-text)]">
                  Reconciliation Sessions
                </h2>
                <a
                  href={`/t/${orgSlug}/payments/reconciliation`}
                  className="text-sm text-[var(--color-action)] hover:text-[var(--color-action-hover)] flex items-center gap-1"
                >
                  View all
                  <svg
                    className="w-4 h-4"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  >
                    <line x1="5" y1="12" x2="19" y2="12" />
                    <polyline points="12 5 19 12 12 19" />
                  </svg>
                </a>
              </div>
              <div className="divide-y divide-[var(--color-border)]">
                {data?.reconciliation_sessions.slice(0, 5).map((session) => (
                  <a
                    key={session.id}
                    href={`/t/${orgSlug}/payments/reconciliation/${session.id}`}
                    className="flex items-center justify-between px-5 py-4 hover:bg-[var(--color-surface-subtle)] transition-colors"
                  >
                    <div className="flex items-center gap-3">
                      <div className="w-8 h-8 rounded-[var(--radius-md)] bg-[var(--color-focus)]/10 flex items-center justify-center">
                        <svg
                          className="w-4 h-4 text-[var(--color-focus)]"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <rect x="3" y="3" width="18" height="18" rx="2" ry="2" />
                          <path d="M9 3v18" />
                        </svg>
                      </div>
                      <div>
                        <p className="font-medium text-[var(--color-text)]">
                          Session {session.id.slice(0, 8)}
                        </p>
                        <p className="text-sm text-[var(--color-text-secondary)]">
                          {formatDate(session.statement_period_start)} –{" "}
                          {formatDate(session.statement_period_end)}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <div className="flex items-center gap-2 text-sm text-[var(--color-text-secondary)]">
                        <span>{session.matched_count} matched</span>
                        <span>{session.partial_count} partial</span>
                        <span>{session.unmatched_count} unmatched</span>
                        <span className="text-[var(--color-blocking-text)]">
                          {session.exception_count} exceptions
                        </span>
                      </div>
                    </div>
                  </a>
                ))}
                {!data?.reconciliation_sessions.length && (
                  <div className="px-5 py-8 text-center text-[var(--color-text-muted)]">
                    No reconciliation sessions.{" "}
                    <a
                      href={`/t/${orgSlug}/payments/reconciliation/new`}
                      className="text-[var(--color-action)] hover:underline"
                    >
                      Run reconciliation
                    </a>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Toasts */}
      {toasts.map((toast) => (
        <div
          key={toast.id}
          className={`fixed bottom-4 right-4 z-50 animate-in slide-in-from-right duration-200 flex items-start gap-3 p-4 rounded-[var(--radius-md)] border shadow-lg shadow-black/5 ${
            toast.type === "success"
              ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)] border-[var(--color-verified-surface)]"
              : "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)] border-[var(--color-blocking-surface)]"
          }`}
        >
          <div className="flex items-center gap-3">
            <div className="flex-shrink-0 mt-0.5">
              <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                {toast.type === "success" && (
                  <path
                    d="M22 11.08V12a10 10 0 1 1-5.93-9.14"
                    strokeWidth="2"
                    fill="none"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                )}
                {toast.type === "error" && (
                  <circle cx="12" cy="12" r="10" strokeWidth="2" fill="none" />
                )}
              </svg>
            </div>
            <p className="text-sm">{toast.message}</p>
          </div>
        </div>
      ))}
    </PageFrame>
  );
}
