// Payment Management Workspace
//
// P11-033 — Payment Management Workspace
//
// Full payment lifecycle UI using CSS variable design system.

import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";

import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { LoadingState } from "@/components/LoadingState";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

type Payment = {
  id: string;
  payment_number: string;
  external_reference: string | null;
  payer_entity_id: string | null;
  payee_entity_id: string | null;
  currency: string;
  amount: string;
  payment_method: string;
  payment_channel: string | null;
  financial_account_id: string | null;
  primary_obligation_id: string | null;
  payment_date: string;
  value_date: string | null;
  status: string;
  requires_approval: boolean;
  approved_by_user_id: string | null;
  approved_at: string | null;
  settled_amount: string;
  settlement_date: string | null;
  fees_amount: string;
  created_at: string;
  created_by_user_id: string;
};

type PaginatedResponse<T> = {
  records: T[];
  total: number;
  page: number;
  page_size: number;
};

type PaymentRecordListResponse = PaginatedResponse<Payment>;

const statusOptions = [
  { value: "", label: "All Statuses" },
  { value: "draft", label: "Draft" },
  { value: "pending_approval", label: "Pending Approval" },
  { value: "approved", label: "Approved" },
  { value: "initiated", label: "Initiated" },
  { value: "processing", label: "Processing" },
  { value: "authorized", label: "Authorized" },
  { value: "settled", label: "Settled" },
  { value: "partially_settled", label: "Partially Settled" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
  { value: "reversed", label: "Reversed" },
  { value: "refunded", label: "Refunded" },
];

const methodOptions = [
  { value: "", label: "All Methods" },
  { value: "bank_transfer", label: "Bank Transfer" },
  { value: "neft", label: "NEFT" },
  { value: "rtgs", label: "RTGS" },
  { value: "imps", label: "IMPS" },
  { value: "upi", label: "UPI" },
  { value: "cheque", label: "Cheque" },
  { value: "cash", label: "Cash" },
  { value: "gateway", label: "Gateway" },
  { value: "wire", label: "Wire" },
];

const statusColors: Record<string, string> = {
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

export function PaymentManagementPage() {
  const { orgSlug } = useParams<{ orgSlug: string }>();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<PaymentRecordListResponse | null>(null);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set());
  const [toasts, setToasts] = useState<
    Array<{ id: number; message: string; type: "success" | "error" }>
  >([]);

  const [filters, setFilters] = useState({
    status: "",
    payment_method: "",
    search: "",
    page: 1,
    page_size: 25,
  });

  const addToast = (message: string, type: "success" | "error" = "success") => {
    const id = Date.now();
    setToasts((prev) => [...prev, { id, message, type }]);
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000);
  };

  const fetchData = useCallback(async () => {
    if (!orgSlug) return;
    try {
      setLoading(true);
      const params = new URLSearchParams();
      if (filters.status) params.set("status", filters.status);
      if (filters.payment_method) params.set("payment_method", filters.payment_method);
      params.set("page", filters.page.toString());
      params.set("page_size", filters.page_size.toString());
      const response = await apiClient.get<PaymentRecordListResponse>(
        `/payments/records?${params.toString()}`,
      );
      setData(response.data);
      setTotal(response.data.total);
      setError(null);
    } catch (err) {
      setError("Failed to load payments");
      console.error(err);
    } finally {
      setLoading(false);
    }
  }, [filters, orgSlug]);

  useEffect(() => {
    void fetchData();
  }, [fetchData]);

  const handleFilterChange = (key: string, value: string) => {
    setFilters((prev) => ({ ...prev, [key]: value, page: 1 }));
  };

  const handlePageChange = (page: number) => {
    setFilters((prev) => ({ ...prev, page }));
  };

  const handleBulkAction = async () => {
    if (selectedIds.size === 0) return;
    if (!window.confirm(`Delete ${selectedIds.size} selected payment record(s)?`)) return;
    try {
      for (const id of selectedIds) {
        await apiClient.delete(`/payments/records/${id}`);
      }
      addToast(`${selectedIds.size} payment record(s) deleted`, "success");
      setSelectedIds(new Set());
      fetchData();
    } catch (err) {
      addToast("Failed to delete selected payment records", "error");
      console.error(err);
    }
  };

  if (!orgSlug) return <LoadingState label="Loading..." />;

  const normalizedSearch = filters.search.trim().toLowerCase();
  const visibleRecords = (data?.records ?? []).filter(
    (record) =>
      !normalizedSearch ||
      `${record.payment_number} ${record.external_reference ?? ""}`
        .toLowerCase()
        .includes(normalizedSearch),
  );
  const totalPages = Math.max(1, Math.ceil(total / filters.page_size));

  return (
    <div className="min-h-screen bg-[var(--color-canvas)]">
      <div className="p-[var(--page-gutter)] bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <div className="max-w-[1400px] mx-auto">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
            <div>
              <h1 className="text-2xl font-semibold text-[var(--color-text)]">
                Payment Management
              </h1>
              <p className="text-[var(--color-text-secondary)] mt-1">
                Create, approve, execute, and track payments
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
                  <path d="M21 12a9 9 0 1 1-6.219-8.56" />
                </svg>
                Refresh
              </Button>
              <Link to={`/t/${orgSlug}/payments/records/new`}>
                <Button disabled={capabilitiesLoading || !capabilities.has("payment.manage")}>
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
              </Link>
            </div>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="p-[var(--page-gutter)] bg-[var(--color-surface)] border-b border-[var(--color-border)]">
        <div className="max-w-[1400px] mx-auto">
          <div className="flex flex-wrap items-center gap-4">
            <div className="flex-1 min-w-[200px]">
              <input
                type="text"
                placeholder="Search payments..."
                value={filters.search}
                onChange={(e) => handleFilterChange("search", e.target.value)}
                className="w-full px-3 py-2 border border-[var(--color-border)] rounded-[var(--radius-md)] bg-[var(--color-surface)] text-[var(--color-text)] placeholder-[var(--color-text-muted)] focus:outline-none focus:ring-2 focus:ring-[var(--color-focus)] focus:border-transparent"
              />
            </div>
            <Select
              value={filters.status}
              onChange={(v) => handleFilterChange("status", v)}
              options={statusOptions}
              placeholder="Status"
              className="w-40"
            />
            <Select
              value={filters.payment_method}
              onChange={(v) => handleFilterChange("payment_method", v)}
              options={methodOptions}
              placeholder="Method"
              className="w-40"
            />
            {selectedIds.size > 0 && (
              <div className="flex items-center gap-2 ml-auto">
                <span className="text-sm text-[var(--color-text-secondary)]">
                  {selectedIds.size} selected
                </span>
                <Button
                  variant="outline"
                  size="sm"
                  onClick={handleBulkAction}
                  disabled={!capabilities.has("payment.manage")}
                  className="text-[var(--color-blocking-text)] hover:bg-[var(--color-blocking-surface)]"
                >
                  Delete Selected
                </Button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Data Table */}
      <div className="p-[var(--page-gutter)]">
        <div className="max-w-[1400px] mx-auto">
          <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] overflow-hidden">
            {loading && !data ? (
              <div className="p-8 text-center">
                <div className="inline-block animate-spin h-8 w-8 border-2 border-[var(--color-focus)] border-t-transparent rounded-full" />
                <p className="mt-2 text-[var(--color-text-secondary)]">Loading payments...</p>
              </div>
            ) : error ? (
              <div className="p-8 text-center text-[var(--color-blocking-text)]">
                <svg
                  className="w-12 h-12 mx-auto mb-4"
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
                <p>{error}</p>
                <Button onClick={fetchData} className="mt-2">
                  Retry
                </Button>
              </div>
            ) : visibleRecords.length > 0 ? (
              <>
                <table className="w-full">
                  <thead>
                    <tr className="bg-[var(--color-surface-subtle)]">
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]"></th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Payment #
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        External Ref
                      </th>
                      <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Amount
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        CCY
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Method
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Payment Date
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Status
                      </th>
                      <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]">
                        Settled
                      </th>
                      <th className="px-4 py-3 text-right text-xs font-semibold tracking-wider uppercase text-[var(--color-text-muted)]"></th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {visibleRecords.map((row) => (
                      <tr
                        key={row.id}
                        className="hover:bg-[var(--color-surface-subtle)] transition-colors"
                      >
                        <td className="px-4 py-3">
                          <input
                            type="checkbox"
                            checked={selectedIds.has(row.id)}
                            onChange={(e) => {
                              const newSelected = new Set(selectedIds);
                              if (e.target.checked) newSelected.add(row.id);
                              else newSelected.delete(row.id);
                              setSelectedIds(newSelected);
                            }}
                            className="rounded border-[var(--color-border)] text-[var(--color-action)] focus:ring-[var(--color-focus)]"
                          />
                        </td>
                        <td className="px-4 py-3">
                          <Link
                            to={`/t/${orgSlug}/payments/records/${row.id}`}
                            className="font-mono font-medium text-[var(--color-text)] hover:text-[var(--color-action)]"
                          >
                            {row.payment_number}
                          </Link>
                        </td>
                        <td className="px-4 py-3">
                          {row.external_reference ? (
                            <span className="font-mono text-sm text-[var(--color-text-secondary)]">
                              {row.external_reference}
                            </span>
                          ) : (
                            <span className="text-[var(--color-text-muted)]">—</span>
                          )}
                        </td>
                        <td className="px-4 py-3">
                          <span className="font-mono font-medium text-[var(--color-text)]">
                            {formatCurrency(row.amount, row.currency)}
                          </span>
                        </td>
                        <td className="px-4 py-3 text-sm text-[var(--color-text-secondary)]">
                          {row.currency}
                        </td>
                        <td className="px-4 py-3">
                          <span className="px-2 py-0.5 text-xs rounded-full bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)]">
                            {row.payment_method.replace("_", " ")}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span className="text-sm text-[var(--color-text-secondary)]">
                            {formatDate(row.payment_date)}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span
                            className={`px-2 py-0.5 text-xs rounded-full ${statusColors[row.status] || "bg-[var(--color-surface-subtle)] text-[var(--color-text-muted)]"}`}
                          >
                            {row.status.replace("_", " ")}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <span className="font-mono text-sm text-[var(--color-text-secondary)]">
                            {formatCurrency(row.settled_amount, row.currency)}
                          </span>
                        </td>
                        <td className="px-4 py-3">
                          <div className="flex items-center justify-end gap-1">
                            <Link
                              to={`/t/${orgSlug}/payments/records/${row.id}`}
                              className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)]"
                              title="View"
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
                                <line x1="5" y1="12" x2="19" y2="12" />
                                <polyline points="12 5 19 12 12 19" />
                              </svg>
                            </Link>
                          </div>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>

                {/* Pagination */}
                <div className="p-4 border-t border-[var(--color-border)] bg-[var(--color-surface-subtle)] flex items-center justify-between">
                  <span className="text-sm text-[var(--color-text-secondary)]">
                    Page {filters.page} of {totalPages}
                  </span>
                  <div className="flex items-center gap-2">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handlePageChange(filters.page - 1)}
                      disabled={filters.page <= 1}
                    >
                      Previous
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => handlePageChange(filters.page + 1)}
                      disabled={filters.page >= totalPages}
                    >
                      Next
                    </Button>
                  </div>
                </div>
              </>
            ) : (
              <div className="p-8 text-center text-[var(--color-text-secondary)]">
                No payments found
              </div>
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
