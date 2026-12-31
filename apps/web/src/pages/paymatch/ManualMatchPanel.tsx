// Manual Match Panel Component
//
// P11-035 — Manual Match Search Interface
// Uses CSS variable design system (like DashboardPage.tsx)

import { useState } from "react";

import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { IconCreditCard, IconFileText, IconLink } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Select } from "@/components/ui/Select";
import { Input } from "@/components/ui/Input";

type PaymentRecord = {
  id: string;
  payment_number: string;
  amount: string;
  currency: string;
  payment_date: string;
  counterparty_name?: string | null;
};

type PaymentObligation = {
  id: string;
  obligation_number: string;
  outstanding_amount: string;
  currency: string;
  due_date: string | null;
  counterparty_name?: string | null;
};

interface ManualMatchPanelProps {
  transactionId: string | null;
  onMatch: (targetType: "payment_record" | "payment_obligation", targetId: string) => void;
}

export function ManualMatchPanel({ transactionId, onMatch }: ManualMatchPanelProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [searchType, setSearchType] = useState<"payments" | "obligations">("payments");
  const [results, setResults] = useState<(PaymentRecord | PaymentObligation)[]>([]);
  const [loading, setLoading] = useState(false);

  const handleSearch = async () => {
    if (!searchQuery.trim()) return;
    try {
      setLoading(true);
      const params = new URLSearchParams();
      params.set("page", "1");
      params.set("page_size", "200");

      const endpoint = searchType === "payments" ? "/payments/records" : "/payments/obligations";

      const response = await apiClient.get<{
        records?: PaymentRecord[];
        obligations?: PaymentObligation[];
      }>(`${endpoint}?${params.toString()}`);
      const items = response.data.records ?? response.data.obligations ?? [];
      setResults(
        items.filter((item) => {
          const reference = "payment_number" in item ? item.payment_number : item.obligation_number;
          const counterparty = item.counterparty_name ?? "";
          return `${reference} ${counterparty}`.toLowerCase().includes(searchQuery.toLowerCase());
        }),
      );
    } catch (err) {
      console.error(err);
      setResults([]);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-full flex flex-col p-5 overflow-auto">
      <h2 className="text-lg font-semibold text-[var(--color-text)] mb-2">Manual Match</h2>
      <p className="mb-5 text-sm text-[var(--color-text-secondary)]">
        {transactionId
          ? `Choose a record to link to bank transaction ${transactionId.slice(0, 8)}…`
          : "Select a transaction from the list first, then choose a payment or obligation to link."}
      </p>

      <div className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-4 mb-5">
        <div className="flex items-center gap-3 mb-4">
          <Select
            value={searchType}
            onChange={(v) => setSearchType(v as "payments" | "obligations")}
            options={[
              { value: "payments", label: "Search Payments" },
              { value: "obligations", label: "Search Obligations" },
            ]}
            className="w-48"
          />
          <Input
            placeholder="Search by reference or counterparty"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSearch()}
            className="flex-1"
          />
          <Button onClick={handleSearch} disabled={loading || !searchQuery.trim()}>
            {loading ? (
              <svg
                className="animate-spin w-4 h-4 mr-2"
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
            ) : (
              <svg
                className="w-4 h-4 mr-2"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <circle cx="11" cy="11" r="8" />
                <path d="M21 21l-4.35-4.35" />
              </svg>
            )}
            Search
          </Button>
        </div>
      </div>

      {!loading && searchQuery.trim() && results.length === 0 && (
        <p className="text-sm text-[var(--color-text-secondary)]">No matching records found.</p>
      )}
      {results.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-sm font-semibold text-[var(--color-text)] mb-3">
            Results ({results.length})
          </h3>
          {results.map((item) => {
            const isPayment = "payment_number" in item;
            const record = item as PaymentRecord | PaymentObligation;
            const number = isPayment
              ? (record as PaymentRecord).payment_number
              : (record as PaymentObligation).obligation_number;
            const amount = isPayment
              ? (record as PaymentRecord).amount
              : (record as PaymentObligation).outstanding_amount;
            const currency = isPayment
              ? (record as PaymentRecord).currency
              : (record as PaymentObligation).currency;
            const date = isPayment
              ? (record as PaymentRecord).payment_date
              : (record as PaymentObligation).due_date;

            return (
              <div
                key={`${"payment_number" in item ? "p" : "o"}-${record.id}`}
                className="bg-[var(--color-surface)] rounded-[var(--radius-md)] border border-[var(--color-border)] p-4 hover:border-[var(--color-focus)] transition-colors"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-10 h-10 rounded-[var(--radius-md)] ${isPayment ? "bg-[var(--color-verified-surface)]/10" : "bg-[var(--color-warning-surface)]/10"} flex items-center justify-center`}
                    >
                      {isPayment ? (
                        <IconCreditCard className="w-5 h-5 text-[var(--color-verified-text)]" />
                      ) : (
                        <IconFileText className="w-5 h-5 text-[var(--color-warning-text)]" />
                      )}
                    </div>
                    <div>
                      <p className="font-medium text-[var(--color-text)]">{number}</p>
                      <p className="text-sm text-[var(--color-text-secondary)]">
                        {formatCurrency(amount, currency)}{" "}
                        {isPayment && date && <span> • {formatDate(date)}</span>}
                        {!isPayment && date && <span> • Due {formatDate(date!)}</span>}
                      </p>
                    </div>
                  </div>
                  <Button
                    variant="ghost"
                    size="sm"
                    disabled={!transactionId}
                    onClick={() =>
                      onMatch(isPayment ? "payment_record" : "payment_obligation", item.id)
                    }
                    className="text-[var(--color-focus)] hover:bg-[var(--color-focus)]/10"
                  >
                    <IconLink className="w-4 h-4 mr-1" />
                    Select
                  </Button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
