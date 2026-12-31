// Unified Payment Matching & Investigation Interface
//
// P11-035 â€” Unified Payment Matching & Investigation Interface
//
// Side-by-side comparison, manual matching, exception handling, bulk operations.
// Uses CSS variable design system (like DashboardPage.tsx)

import { useCallback, useEffect, useState } from "react";
import { readCsrfToken } from "@/auth";
import { Link, useParams, useSearchParams } from "react-router";

import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { LoadingState } from "@/components/LoadingState";
import { ManualMatchPanel } from "./ManualMatchPanel";

type BankTransaction = {
  id: string;
  transaction_date: string;
  value_date: string | null;
  description: string;
  reference: string | null;
  counterparty_name: string | null;
  counterparty_account: string | null;
  direction: "debit" | "credit";
  amount: string;
  currency: string;
  running_balance: string | null;
  category_id: string | null;
  category_name: string | null;
  is_reconciled: boolean;
  matched_payment_record_id: string | null;
  matched_obligation_id: string | null;
  match_confidence: string | null;
  match_method: string | null;
  created_at: string;
};

type MatchCandidate = {
  type: "payment" | "obligation";
  id: string;
  reference: string;
  amount: string;
  currency: string;
  date: string | null;
  counterparty: string | null;
  confidence: number;
  match_reasons: string[];
};

type PaginatedResponse<T> = {
  records: T[];
  total: number;
  page: number;
  page_size: number;
};

export function MatchingInvestigationPage() {
  const { orgSlug } = useParams<{ orgSlug: string }>();
  const [searchParams] = useSearchParams();

  const [activeMode, setActiveMode] = useState<"unidentified" | "manual">("unidentified");

  const [selectedTransaction, setSelectedTransaction] = useState<BankTransaction | null>(null);
  const [candidates, setCandidates] = useState<MatchCandidate[]>([]);
  const [candidatesLoading, setCandidatesLoading] = useState(false);

  const [filters, setFilters] = useState({
    search: "",
    page: 1,
    page_size: 25,
  });

  const [unidentified, setUnidentified] = useState<PaginatedResponse<BankTransaction> | null>(null);
  const [loading, setLoading] = useState(false);
  const [toasts, setToasts] = useState<
    Array<{ id: number; message: string; type: "success" | "error" }>
  >([]);

  const addToast = useCallback((message: string, type: "success" | "error" = "success") => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000);
  }, []);

  const fetchData = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setLoading(true);
      if (activeMode === "unidentified") {
        const query = new URLSearchParams({
          page: filters.page.toString(),
          page_size: filters.page_size.toString(),
        });
        let endpoint = "/payments/investigation/unidentified";
        if (filters.search.trim()) {
          query.set("query", filters.search.trim());
          endpoint = "/payments/investigation/search";
        }
        const response = await apiClient.get<[BankTransaction[], number]>(
          `${endpoint}?${query.toString()}`,
        );
        setUnidentified({
          records: response.data[0],
          total: response.data[1],
          page: filters.page,
          page_size: filters.page_size,
        });
      }
    } catch (err) {
      console.error(err);
      addToast("Failed to load data", "error");
    } finally {
      setLoading(false);
    }
  }, [activeMode, addToast, filters.page, filters.page_size, filters.search, orgSlug]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const fetchCandidates = useCallback(async (transactionId: string) => {
    try {
      setCandidatesLoading(true);
      const response = await apiClient.get<Array<Record<string, unknown>>>(
        `/payments/investigation/suggest/${transactionId}`,
      );
      setCandidates(
        response.data.map((candidate) => ({
          type: candidate.type as "payment" | "obligation",
          id: String(candidate.id),
          reference: String(candidate.reference ?? ""),
          amount: String(candidate.amount ?? "0"),
          currency: String(candidate.currency ?? "USD"),
          date: candidate.date ? String(candidate.date) : null,
          counterparty: candidate.counterparty ? String(candidate.counterparty) : null,
          confidence: Number(candidate.confidence ?? 0),
          match_reasons: [
            String(candidate.explanation ?? candidate.match_type ?? "Suggested by PayMatch"),
          ],
        })),
      );
    } catch (err) {
      console.error(err);
      setCandidates([]);
    } finally {
      setCandidatesLoading(false);
    }
  }, []);

  const handleSelectTransaction = useCallback(
    (txn: BankTransaction) => {
      setSelectedTransaction(txn);

      void fetchCandidates(txn.id);
    },
    [fetchCandidates],
  );

  useEffect(() => {
    const requestedId = searchParams.get("transaction");
    const transaction = requestedId
      ? unidentified?.records.find((item) => item.id === requestedId)
      : undefined;
    if (transaction && selectedTransaction?.id !== transaction.id)
      handleSelectTransaction(transaction);
  }, [handleSelectTransaction, searchParams, selectedTransaction?.id, unidentified]);

  const handleConfirmMatch = async (
    transactionId: string,
    targetType: string,
    targetId: string,
  ) => {
    try {
      const normalizedType =
        targetType === "payment"
          ? "payment_record"
          : targetType === "obligation"
            ? "payment_obligation"
            : targetType;
      const params = new URLSearchParams({
        transaction_id: transactionId,
        target_type: normalizedType,
        target_id: targetId,
      });
      const csrf = readCsrfToken();
      await apiClient.post(
        `/payments/investigation/match?${params.toString()}`,
        {},
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      addToast("Match confirmed", "success");
      fetchData();
      setSelectedTransaction(null);
      setCandidates([]);
    } catch (err) {
      addToast("Failed to confirm match", "error");
      console.error(err);
    }
  };

  const handleRejectMatch = () => {
    setSelectedTransaction(null);
    setCandidates([]);
  };

  if (!orgSlug) return <LoadingState label="Loading..." />;

  return (
    <div className="min-h-screen bg-[var(--color-canvas)] flex flex-col">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 p-[var(--page-gutter)] bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <div>
          <h1 className="text-2xl font-semibold text-[var(--color-text)]">
            Matching & Investigation
          </h1>
          <p className="text-[var(--color-text-secondary)] mt-1">
            Review unidentified transactions and manually link payments
          </p>
        </div>
        <div className="flex items-center gap-3">
          <Button variant="outline" onClick={fetchData} disabled={loading}>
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
              <path d="M21 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8" />
              <path d="M21 12a9 9 0 1 1-9 9 9.75 9.75 0 0 1 6.74-2.74L21 16" />
            </svg>
            Refresh
          </Button>
        </div>
      </div>

      {/* Mode Tabs */}
      <div className="bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <nav className="flex px-[var(--page-gutter)]" aria-label="Investigation modes">
          <Link
            to={`/t/${orgSlug}/payments/reconciliation`}
            className="px-4 py-3 text-sm font-medium border-b-2 border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
          >
            Reconciliation &amp; exceptions
          </Link>
          <button
            onClick={() => setActiveMode("unidentified")}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeMode === "unidentified"
                ? "border-[var(--color-warning-text)] text-[var(--color-warning-text)]"
                : "border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
            }`}
          >
            Unidentified
            {unidentified?.total && (
              <span className="ml-2 px-2 py-0.5 text-xs rounded-full bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]">
                {unidentified.total}
              </span>
            )}
          </button>
          <button
            onClick={() => setActiveMode("manual")}
            className={`px-4 py-3 text-sm font-medium border-b-2 transition-colors ${
              activeMode === "manual"
                ? "border-[var(--color-focus)] text-[var(--color-focus)]"
                : "border-transparent text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
            }`}
          >
            Manual Match
            <svg
              className="w-4 h-4 inline ml-1"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71" />
              <path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71" />
            </svg>
          </button>
        </nav>
      </div>

      {/* Main Content - Split View */}
      <div className="flex-1 overflow-hidden">
        <div
          className="flex h-full"
          style={{ display: "flex", flexDirection: "row", height: "100%" }}
        >
          {/* Left Panel - List */}
          <div
            className="flex flex-col overflow-hidden bg-[var(--color-surface)]"
            style={{ width: "65%", minWidth: "300px", maxWidth: "1000px" }}
          >
            {/* Filters */}
            <div className="p-4 border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] flex flex-wrap items-center gap-4">
              <Input
                placeholder={"Search transactions..."}
                value={filters.search}
                onChange={(e) =>
                  setFilters((prev) => ({ ...prev, search: e.target.value, page: 1 }))
                }
                leftIcon={
                  <svg
                    className="w-4 h-4 text-[var(--color-text-muted)]"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                    strokeWidth="2"
                  >
                    <circle cx="11" cy="11" r="8" />
                    <path d="M21 21l-4.35-4.35" />
                  </svg>
                }
                className="w-64"
              />
              <div className="flex-1" />
              <span className="text-sm text-[var(--color-text-muted)]">{`${unidentified?.total || 0} transactions`}</span>
            </div>

            {/* List */}
            <div className="flex-1 overflow-auto">
              {loading ? (
                <div className="p-8 text-center text-[var(--color-text-secondary)]">
                  Loading transactions…
                </div>
              ) : (
                <UnidentifiedList
                  transactions={unidentified}
                  onSelect={handleSelectTransaction}
                  selectedId={selectedTransaction?.id ?? null}
                />
              )}
            </div>

            {/* Pagination */}
            <div className="p-4 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] flex items-center justify-between">
              <span className="text-sm text-[var(--color-text-secondary)]">
                Page {filters.page} of{" "}
                {Math.max(1, Math.ceil((unidentified?.total ?? 0) / filters.page_size))}
              </span>
              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setFilters((p) => ({ ...p, page: p.page - 1 }))}
                  disabled={filters.page <= 1}
                >
                  Previous
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => setFilters((p) => ({ ...p, page: p.page + 1 }))}
                  disabled={
                    filters.page >=
                    Math.max(1, Math.ceil((unidentified?.total ?? 0) / filters.page_size))
                  }
                >
                  Next
                </Button>
              </div>
            </div>
          </div>

          {/* Right Panel - Detail */}
          <div
            className="flex flex-col bg-[var(--color-surface-subtle)] border-l border-[var(--color-border)]"
            style={{ width: "35%", minWidth: "300px", maxWidth: "500px" }}
          >
            {activeMode === "manual" ? (
              <ManualMatchPanel
                transactionId={selectedTransaction?.id ?? null}
                onMatch={(type, id) =>
                  selectedTransaction && handleConfirmMatch(selectedTransaction.id, type, id)
                }
              />
            ) : selectedTransaction ? (
              <>
                <TransactionDetailPanel
                  transaction={selectedTransaction}
                  candidates={candidates}
                  candidatesLoading={candidatesLoading}
                  onConfirmMatch={(targetType, targetId) =>
                    handleConfirmMatch(selectedTransaction.id, targetType, targetId)
                  }
                  onRejectMatch={handleRejectMatch}
                  onClose={() => setSelectedTransaction(null)}
                />
              </>
            ) : (
              <EmptyDetailPanel mode={activeMode} />
            )}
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
    </div>
  );
}

// Sub-components
function UnidentifiedList({
  transactions,
  onSelect,
  selectedId,
}: {
  transactions: PaginatedResponse<BankTransaction> | null;
  onSelect: (txn: BankTransaction) => void;
  selectedId: string | null;
}) {
  if (!transactions?.records.length) {
    return (
      <div className="p-8 text-center text-[var(--color-text-muted)]">
        <svg
          className="w-12 h-12 mx-auto mb-4 text-[var(--color-text-muted)]"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          strokeWidth="2"
        >
          <circle cx="12" cy="12" r="10" />
          <path d="M12 16v-4" />
          <path d="M12 8h.01" />
        </svg>
        <h3 className="text-lg font-medium text-[var(--color-text)]">
          No unidentified transactions
        </h3>
        <p className="text-[var(--color-text-secondary)] mt-1">
          All transactions have been categorized or reconciled.
        </p>
      </div>
    );
  }

  return (
    <div className="divide-y divide-[var(--color-border)]">
      {transactions.records.map((txn) => (
        <button
          key={txn.id}
          onClick={() => onSelect(txn)}
          className={`w-full px-5 py-4 text-left transition-colors ${
            selectedId === txn.id
              ? "bg-[var(--color-focus)]/5 border-l-4 border-[var(--color-focus)]"
              : "hover:bg-[var(--color-surface-subtle)]"
          }`}
        >
          <div className="flex items-center justify-between gap-4">
            <div className="flex items-center gap-3 flex-1 min-w-0">
              <div
                className={`w-10 h-10 rounded-[var(--radius-md)] ${txn.direction === "debit" ? "bg-[var(--color-blocking-surface)]" : "bg-[var(--color-verified-surface)]"} flex items-center justify-center flex-shrink-0`}
              >
                <svg
                  className={`w-5 h-5 ${txn.direction === "debit" ? "text-[var(--color-blocking-text)] rotate-180" : "text-[var(--color-verified-text)]"}`}
                  fill="none"
                  stroke="currentColor"
                  viewBox="0 0 24 24"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                >
                  <path d="M5 12h14" />
                  <path d="M12 5l7 7-7 7" />
                </svg>
              </div>
              <div className="min-w-0">
                <p className="font-medium text-[var(--color-text)] truncate">{txn.description}</p>
                <div className="flex items-center gap-3 text-sm text-[var(--color-text-secondary)] mt-1">
                  <span
                    className={`font-mono ${txn.direction === "debit" ? "text-[var(--color-blocking-text)]" : "text-[var(--color-verified-text)]"}`}
                  >
                    {txn.direction === "debit" ? "-" : "+"}
                    {formatCurrency(txn.amount, txn.currency)}
                  </span>
                  <span>{formatDate(txn.transaction_date)}</span>
                  {txn.counterparty_name && (
                    <span className="truncate max-w-xs">{txn.counterparty_name}</span>
                  )}
                  {!txn.category_name && (
                    <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]">
                      Uncategorized
                    </span>
                  )}
                </div>
              </div>
            </div>
            <svg
              className="w-4 h-4 text-[var(--color-text-muted)] flex-shrink-0"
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
          </div>
        </button>
      ))}
    </div>
  );
}

function TransactionDetailPanel({
  transaction,
  candidates,
  candidatesLoading,
  onConfirmMatch,
  onRejectMatch,
  onClose,
}: {
  transaction: BankTransaction;
  candidates: MatchCandidate[];
  candidatesLoading: boolean;
  onConfirmMatch: (targetType: string, targetId: string) => void;
  onRejectMatch: () => void;
  onClose: () => void;
}) {
  return (
    <div className="h-full flex flex-col p-5 overflow-auto">
      <div className="flex items-center justify-between mb-5">
        <h2 className="text-lg font-semibold text-[var(--color-text)]">Transaction Details</h2>
        <Button variant="ghost" size="sm" onClick={onClose}>
          <svg
            className="w-4 h-4"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
          >
            <line x1="18" y1="6" x2="6" y2="18" />
            <line x1="6" y1="6" x2="18" y2="18" />
          </svg>
        </Button>
      </div>

      <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-4 mb-5">
        <div className="grid grid-cols-2 gap-4 text-sm">
          <div>
            <p className="text-[var(--color-text-secondary)]">Description</p>
            <p className="font-medium text-[var(--color-text)]">{transaction.description}</p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Reference</p>
            <p className="font-mono text-[var(--color-text)]">{transaction.reference || "â€”"}</p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Counterparty</p>
            <p className="text-[var(--color-text)]">{transaction.counterparty_name || "â€”"}</p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Account</p>
            <p className="font-mono text-[var(--color-text)]">
              {transaction.counterparty_account || "â€”"}
            </p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Amount</p>
            <p
              className={`font-mono font-semibold text-lg ${transaction.direction === "debit" ? "text-[var(--color-blocking-text)]" : "text-[var(--color-verified-text)]"}`}
            >
              {transaction.direction === "debit" ? "-" : "+"}
              {formatCurrency(transaction.amount, transaction.currency)}
            </p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Date</p>
            <p className="text-[var(--color-text)]">{formatDate(transaction.transaction_date)}</p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Value Date</p>
            <p className="text-[var(--color-text)]">
              {transaction.value_date ? formatDate(transaction.value_date) : "â€”"}
            </p>
          </div>
          <div>
            <p className="text-[var(--color-text-secondary)]">Category</p>
            <p className="text-[var(--color-text)]">
              {transaction.category_name || (
                <span className="text-[var(--color-warning-text)]">Uncategorized</span>
              )}
            </p>
          </div>
        </div>
      </div>

      <div>
        <h3 className="text-lg font-semibold text-[var(--color-text)] mb-3">
          Match Candidates ({candidates.length})
        </h3>
        {candidatesLoading ? (
          <div className="p-4 text-center">
            <div className="inline-block animate-spin h-8 w-8 border-2 border-[var(--color-focus)] border-t-transparent rounded-full" />
            <p className="mt-2 text-[var(--color-text-secondary)]">Finding matches...</p>
          </div>
        ) : candidates.length === 0 ? (
          <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-6 text-center text-[var(--color-text-secondary)]">
            <svg
              className="w-10 h-10 mx-auto mb-2 text-[var(--color-text-muted)]"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
            >
              <circle cx="12" cy="12" r="10" />
              <path d="M12 16v-4" />
              <path d="M12 8h.01" />
            </svg>
            <p>No match candidates found</p>
            <p className="text-sm mt-1">Try adjusting matching thresholds or search manually</p>
          </div>
        ) : (
          <div className="space-y-2">
            {candidates.map((candidate) => (
              <div
                key={`${candidate.type}-${candidate.id}`}
                className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-4 hover:border-[var(--color-focus)] transition-colors"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-10 h-10 rounded-[var(--radius-md)] ${candidate.type === "payment" ? "bg-[var(--color-verified-surface)]/10" : "bg-[var(--color-warning-surface)]/10"} flex items-center justify-center`}
                    >
                      {candidate.type === "payment" ? (
                        <svg
                          className="w-5 h-5 text-[var(--color-verified-text)]"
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
                      ) : (
                        <svg
                          className="w-5 h-5 text-[var(--color-warning-text)]"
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
                      )}
                    </div>
                    <div>
                      <p className="font-medium text-[var(--color-text)]">
                        {candidate.type === "payment" ? "Payment" : "Obligation"}:{" "}
                        {candidate.reference}
                      </p>
                      <p className="text-sm text-[var(--color-text-secondary)]">
                        {formatCurrency(candidate.amount, candidate.currency)} â€¢{" "}
                        {candidate.date ? formatDate(candidate.date) : "No date"}
                        {candidate.counterparty && ` â€¢ ${candidate.counterparty}`}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <div className="text-right">
                      <p className="font-semibold text-lg text-[var(--color-focus)]">
                        {(candidate.confidence * 100).toFixed(1)}%
                      </p>
                      <p className="text-xs text-[var(--color-text-secondary)]">Confidence</p>
                    </div>
                    <div className="flex gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => onConfirmMatch(candidate.type, candidate.id)}
                        className="text-[var(--color-verified-text)] hover:bg-[var(--color-verified-surface)]/10"
                      >
                        <svg
                          className="w-4 h-4 mr-1"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <path d="M22 11.08V12a10 10 0 1 1-5.93-9.14" />
                          <polyline points="22 4 12 14.01 9 11.01" />
                        </svg>
                        Confirm
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={onRejectMatch}
                        className="text-[var(--color-blocking-text)] hover:bg-[var(--color-blocking-surface)]/10"
                      >
                        <svg
                          className="w-4 h-4"
                          fill="none"
                          stroke="currentColor"
                          viewBox="0 0 24 24"
                          strokeWidth="2"
                          strokeLinecap="round"
                          strokeLinejoin="round"
                        >
                          <circle cx="12" cy="12" r="10" />
                          <line x1="15" y1="9" x2="9" y2="15" />
                          <line x1="9" y1="9" x2="15" y2="15" />
                        </svg>
                      </Button>
                    </div>
                  </div>
                </div>
                <div className="mt-2 pt-2 border-t border-[var(--color-border)]">
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    Match reasons: {candidate.match_reasons.join(", ")}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="flex gap-3 mt-5 pt-5 border-t border-[var(--color-border)]">
          <Button onClick={onRejectMatch} className="flex-1" variant="outline">
            <svg
              className="w-4 h-4 mr-2"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <circle cx="12" cy="12" r="10" />
              <line x1="15" y1="9" x2="9" y2="15" />
              <line x1="9" y1="9" x2="15" y2="15" />
            </svg>
            Skip transaction
          </Button>
          <Button onClick={onClose} variant="ghost">
            <svg
              className="w-4 h-4 mr-2"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            >
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
            Close
          </Button>
        </div>
      </div>
    </div>
  );
}

function EmptyDetailPanel({ mode }: { mode: string }) {
  const title = mode === "manual" ? "Manual Match" : "Select a transaction";
  const description =
    mode === "manual"
      ? "Choose a transaction first, then search for a payment or obligation to link."
      : "Choose an unidentified transaction to inspect suggested payment matches.";
  return (
    <div className="flex h-full flex-col items-center justify-center p-10 text-center">
      <svg
        className="mb-4 h-12 w-12 text-[var(--color-text-muted)]"
        fill="none"
        stroke="currentColor"
        viewBox="0 0 24 24"
        strokeWidth="2"
      >
        <circle cx="11" cy="11" r="8" />
        <path d="m21 21-4.35-4.35" />
      </svg>
      <h2 className="text-xl font-semibold text-[var(--color-text)]">{title}</h2>
      <p className="mt-2 max-w-md text-[var(--color-text-secondary)]">{description}</p>
    </div>
  );
}
