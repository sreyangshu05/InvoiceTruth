import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";

type Statement = {
  id: string;
  financial_account_id: string;
  statement_number: string | null;
  statement_period_start: string;
  statement_period_end: string;
  opening_balance: string;
  closing_balance: string;
  currency: string;
  import_source: string;
  import_status: string;
  import_error: string | null;
  transaction_count: number;
};
type Transaction = {
  id: string;
  transaction_date: string;
  description: string;
  reference: string | null;
  direction: "debit" | "credit";
  amount: string;
  currency: string;
  running_balance: string | null;
  is_reconciled: boolean;
};

export function BankStatementDetailPage() {
  const { orgSlug = "", statementId = "" } = useParams();
  const [statement, setStatement] = useState<Statement | null>(null);
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statementResponse, transactionResponse] = await Promise.all([
        apiClient.get<Statement>(`/payments/bank-statements/${statementId}`),
        apiClient.get<{ transactions: Transaction[] }>(
          `/payments/bank-statements/${statementId}/transactions?page=1&page_size=200`,
        ),
      ]);
      setStatement(statementResponse.data);
      setTransactions(transactionResponse.data.transactions);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load this bank statement.");
    } finally {
      setLoading(false);
    }
  }, [statementId]);
  useEffect(() => {
    void load();
  }, [load]);
  if (loading) return <LoadingState label="Loading bank statement" />;
  if (error || !statement)
    return (
      <ErrorState
        title="Statement unavailable"
        description={error ?? undefined}
        onRetry={() => void load()}
      />
    );

  return (
    <PageFrame
      breadcrumb={[
        { label: "PayMatch", to: `/t/${orgSlug}/payments` },
        { label: "Bank statements", to: `/t/${orgSlug}/payments/reconciliation` },
        { label: statement.statement_number ?? "Statement details" },
      ]}
      title={statement.statement_number ?? "Bank statement"}
      description={`${formatDate(statement.statement_period_start)} – ${formatDate(statement.statement_period_end)}`}
    >
      <div className="space-y-5">
        <section className="grid gap-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <p className="text-sm text-[var(--color-text-secondary)]">Opening balance</p>
            <p className="mt-1 font-mono font-semibold">
              {formatCurrency(statement.opening_balance, statement.currency)}
            </p>
          </div>
          <div>
            <p className="text-sm text-[var(--color-text-secondary)]">Closing balance</p>
            <p className="mt-1 font-mono font-semibold">
              {formatCurrency(statement.closing_balance, statement.currency)}
            </p>
          </div>
          <div>
            <p className="text-sm text-[var(--color-text-secondary)]">Import status</p>
            <p className="mt-1 capitalize">{statement.import_status.replaceAll("_", " ")}</p>
          </div>
          <div>
            <p className="text-sm text-[var(--color-text-secondary)]">Transactions</p>
            <p className="mt-1">{statement.transaction_count}</p>
          </div>
        </section>
        {statement.import_error && (
          <p
            role="alert"
            className="rounded bg-[var(--color-blocking-surface)] p-3 text-sm text-[var(--color-blocking-text)]"
          >
            {statement.import_error}
          </p>
        )}
        <section className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
          <h2 className="p-4 text-lg font-semibold">Statement transactions</h2>
          {transactions.length ? (
            <table className="w-full text-sm">
              <thead className="bg-[var(--color-surface-subtle)] text-left text-xs uppercase">
                <tr>
                  <th className="p-3">Date</th>
                  <th className="p-3">Description</th>
                  <th className="p-3">Reference</th>
                  <th className="p-3 text-right">Amount</th>
                  <th className="p-3 text-right">Balance</th>
                  <th className="p-3">Reconciliation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {transactions.map((row) => (
                  <tr key={row.id}>
                    <td className="p-3">{formatDate(row.transaction_date)}</td>
                    <td className="p-3">{row.description}</td>
                    <td className="p-3 font-mono">{row.reference ?? "—"}</td>
                    <td
                      className={`p-3 text-right font-mono ${row.direction === "debit" ? "text-[var(--color-blocking-text)]" : "text-[var(--color-verified-text)]"}`}
                    >
                      {row.direction === "debit" ? "−" : "+"}
                      {formatCurrency(row.amount, row.currency)}
                    </td>
                    <td className="p-3 text-right font-mono">
                      {row.running_balance
                        ? formatCurrency(row.running_balance, row.currency)
                        : "—"}
                    </td>
                    <td className="p-3">{row.is_reconciled ? "Reconciled" : "Needs review"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="p-8 text-center text-sm text-[var(--color-text-secondary)]">
              No transactions were imported for this statement yet.
            </p>
          )}
        </section>
        <Link
          to={`/t/${orgSlug}/payments/reconciliation`}
          className="inline-block rounded border border-[var(--color-border)] px-4 py-2 text-sm"
        >
          Back to reconciliation
        </Link>
      </div>
    </PageFrame>
  );
}
