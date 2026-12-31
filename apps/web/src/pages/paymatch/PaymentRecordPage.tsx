import { type FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";

type PaymentRecord = {
  id: string;
  payment_number: string;
  external_reference: string | null;
  currency: string;
  amount: string;
  payment_method: string;
  payment_date: string;
  value_date: string | null;
  status: string;
  requires_approval: boolean;
  settled_amount: string;
  settlement_date: string | null;
  processing_error: string | null;
};
type OutstandingObligation = {
  id: string;
  obligation_number: string;
  counterparty_name: string | null;
  currency: string;
  outstanding_amount: string;
};
type StatusHistory = {
  id: string;
  from_status: string | null;
  to_status: string;
  transitioned_at: string;
  transition_reason: string | null;
  transition_metadata: Record<string, unknown> | null;
};

const methods = [
  "bank_transfer",
  "neft",
  "rtgs",
  "imps",
  "upi",
  "card",
  "cheque",
  "cash",
  "gateway",
  "wire",
  "other",
];

export function PaymentRecordPage() {
  const { orgSlug = "", paymentId } = useParams();
  const navigate = useNavigate();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [payment, setPayment] = useState<PaymentRecord | null>(null);
  const [obligations, setObligations] = useState<OutstandingObligation[]>([]);
  const [history, setHistory] = useState<StatusHistory[]>([]);
  const [allocation, setAllocation] = useState({
    payment_obligation_id: "",
    amount: "",
    notes: "",
  });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    payment_number: "",
    amount: "",
    currency: "USD",
    payment_method: "bank_transfer",
    payment_date: new Date().toISOString().slice(0, 10),
    external_reference: "",
    description: "",
    requires_approval: false,
  });

  const loadPayment = useCallback(async () => {
    if (!paymentId) return;
    setError(null);
    try {
      const [response, obligationResponse, historyResponse] = await Promise.all([
        apiClient.get<PaymentRecord>(`/payments/records/${paymentId}`),
        apiClient.get<OutstandingObligation[]>("/payments/obligations/outstanding"),
        apiClient
          .get<StatusHistory[]>(`/payments/status-history/payment_record/${paymentId}`)
          .catch(() => ({ data: [] as StatusHistory[] })),
      ]);
      setPayment(response.data);
      setObligations(
        obligationResponse.data.filter((item) => item.currency === response.data.currency),
      );
      setHistory(historyResponse.data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load the payment record.");
    }
  }, [paymentId]);

  useEffect(() => {
    void loadPayment();
  }, [loadPayment]);

  const createPayment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const response = await apiClient.post<PaymentRecord>("/payments/records", {
        ...form,
        payment_date: new Date(`${form.payment_date}T00:00:00Z`).toISOString(),
        external_reference: form.external_reference || null,
        requires_approval: form.requires_approval,
      });
      navigate(`/t/${orgSlug}/payments/records/${response.data.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the payment record.");
    } finally {
      setBusy(false);
    }
  };

  const runAction = async (action: "approve" | "execute") => {
    if (!paymentId) return;
    setBusy(true);
    setError(null);
    try {
      const csrf = readCsrfToken();
      await apiClient.post(
        `/payments/records/${paymentId}/${action}`,
        {},
        { headers: csrf ? { "X-CSRF-Token": csrf } : undefined },
      );
      await loadPayment();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : `Could not ${action} this payment.`);
    } finally {
      setBusy(false);
    }
  };

  const allocatePayment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!paymentId) return;
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`/payments/records/${paymentId}/allocate`, {
        payment_record_id: paymentId,
        payment_obligation_id: allocation.payment_obligation_id,
        amount: allocation.amount,
        allocation_date: new Date().toISOString(),
        notes: allocation.notes || null,
      });
      setAllocation({ payment_obligation_id: "", amount: "", notes: "" });
      await loadPayment();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not allocate this payment.");
    } finally {
      setBusy(false);
    }
  };

  if (paymentId && !payment && !error) return <LoadingState label="Loading payment record" />;
  if (paymentId && error && !payment)
    return (
      <ErrorState
        title="Payment unavailable"
        description={error}
        onRetry={() => void loadPayment()}
      />
    );

  return (
    <PageFrame
      breadcrumb={[
        { label: "PayMatch", to: `/t/${orgSlug}/payments` },
        { label: "Payments", to: `/t/${orgSlug}/payments/records` },
        { label: paymentId ? (payment?.payment_number ?? "Payment details") : "New payment" },
      ]}
      title={paymentId ? "Payment record" : "Create payment record"}
      description={
        paymentId
          ? "Review the payment lifecycle and settlement details."
          : "Record a payment for tracking, approval, and reconciliation."
      }
    >
      {error && (
        <p
          role="alert"
          className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm text-[var(--color-blocking-text)]"
        >
          {error}
        </p>
      )}
      {!paymentId ? (
        <form
          onSubmit={createPayment}
          className="max-w-2xl space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        >
          {!capabilitiesLoading && !capabilities.has("payment.manage") && (
            <p className="rounded bg-[var(--color-warning-surface)] p-3 text-sm text-[var(--color-warning-text)]">
              Your role cannot create payment records.
            </p>
          )}
          <label className="block text-sm">
            Payment number
            <input
              required
              maxLength={64}
              value={form.payment_number}
              onChange={(e) => setForm({ ...form, payment_number: e.target.value })}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Amount
              <input
                required
                min="0.01"
                step="0.01"
                type="number"
                value={form.amount}
                onChange={(e) => setForm({ ...form, amount: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
            <label className="block text-sm">
              Currency
              <input
                required
                minLength={3}
                maxLength={3}
                value={form.currency}
                onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2 uppercase"
              />
            </label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Payment method
              <select
                value={form.payment_method}
                onChange={(e) => setForm({ ...form, payment_method: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              >
                {methods.map((method) => (
                  <option key={method} value={method}>
                    {method.replaceAll("_", " ")}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Payment date
              <input
                required
                type="date"
                value={form.payment_date}
                onChange={(e) => setForm({ ...form, payment_date: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
          </div>
          <label className="block text-sm">
            External reference (optional)
            <input
              maxLength={128}
              value={form.external_reference}
              onChange={(e) => setForm({ ...form, external_reference: e.target.value })}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.requires_approval}
              onChange={(e) => setForm({ ...form, requires_approval: e.target.checked })}
            />
            Require approval before execution
          </label>
          <label className="block text-sm">
            Description (optional)
            <textarea
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              rows={3}
            />
          </label>
          <div className="flex justify-end gap-2">
            <Link to={`/t/${orgSlug}/payments/records`}>
              <Button variant="outline" type="button">
                Cancel
              </Button>
            </Link>
            <Button
              type="submit"
              disabled={busy || capabilitiesLoading || !capabilities.has("payment.manage")}
            >
              {busy ? "Saving…" : "Create payment"}
            </Button>
          </div>
        </form>
      ) : payment ? (
        <div className="max-w-3xl space-y-5">
          <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-xl font-semibold">{payment.payment_number}</h2>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                  {payment.external_reference || "No external reference"}
                </p>
              </div>
              <span className="rounded-full bg-[var(--color-surface-subtle)] px-3 py-1 text-sm capitalize">
                {payment.status.replaceAll("_", " ")}
              </span>
            </div>
            <dl className="mt-6 grid gap-4 sm:grid-cols-2">
              <div>
                <dt className="text-sm text-[var(--color-text-secondary)]">Amount</dt>
                <dd className="mt-1 font-mono text-lg font-semibold">
                  {formatCurrency(payment.amount, payment.currency)}
                </dd>
              </div>
              <div>
                <dt className="text-sm text-[var(--color-text-secondary)]">Settled</dt>
                <dd className="mt-1 font-mono">
                  {formatCurrency(payment.settled_amount, payment.currency)}
                </dd>
              </div>
              <div>
                <dt className="text-sm text-[var(--color-text-secondary)]">Method</dt>
                <dd className="mt-1 capitalize">{payment.payment_method.replaceAll("_", " ")}</dd>
              </div>
              <div>
                <dt className="text-sm text-[var(--color-text-secondary)]">Payment date</dt>
                <dd className="mt-1">{formatDate(payment.payment_date)}</dd>
              </div>
              <div>
                <dt className="text-sm text-[var(--color-text-secondary)]">Settlement date</dt>
                <dd className="mt-1">
                  {payment.settlement_date ? formatDate(payment.settlement_date) : "Not settled"}
                </dd>
              </div>
            </dl>
            {payment.processing_error && (
              <p className="mt-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm text-[var(--color-blocking-text)]">
                {payment.processing_error}
              </p>
            )}
          </section>
          <div className="flex flex-wrap gap-3">
            {payment.status === "pending_approval" && capabilities.has("approval.decide") && (
              <Button disabled={busy} onClick={() => void runAction("approve")}>
                Approve
              </Button>
            )}
            {payment.status === "approved" && capabilities.has("payment.manage") && (
              <Button disabled={busy} onClick={() => void runAction("execute")}>
                Execute payment
              </Button>
            )}
            <Link to={`/t/${orgSlug}/payments/records`}>
              <Button variant="outline">Back to payments</Button>
            </Link>
          </div>
          <form
            onSubmit={allocatePayment}
            className="space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
          >
            <div>
              <h2 className="text-lg font-semibold">Allocate to an obligation</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Allocate all or part of this payment to an outstanding obligation in the same
                currency.
              </p>
            </div>
            <label className="block text-sm">
              Obligation
              <select
                required
                value={allocation.payment_obligation_id}
                onChange={(event) =>
                  setAllocation({ ...allocation, payment_obligation_id: event.target.value })
                }
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              >
                <option value="">Choose obligation</option>
                {obligations.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.obligation_number} · {item.counterparty_name ?? "Unknown counterparty"} ·{" "}
                    {formatCurrency(item.outstanding_amount, item.currency)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Allocation amount
              <input
                required
                type="number"
                min="0.01"
                step="0.01"
                value={allocation.amount}
                onChange={(event) => setAllocation({ ...allocation, amount: event.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
            <label className="block text-sm">
              Notes
              <input
                value={allocation.notes}
                onChange={(event) => setAllocation({ ...allocation, notes: event.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
            <Button
              type="submit"
              disabled={
                busy ||
                capabilitiesLoading ||
                !capabilities.has("allocation.manage") ||
                obligations.length === 0
              }
            >
              Record allocation
            </Button>
            {obligations.length === 0 && (
              <p className="text-sm text-[var(--color-text-secondary)]">
                No outstanding obligations in {payment.currency} are available.
              </p>
            )}
          </form>
          <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <h2 className="mb-3 text-lg font-semibold">Status history</h2>
            {history.length ? (
              <ol className="space-y-3">
                {history.map((event) => (
                  <li key={event.id} className="border-l-2 border-[var(--color-border)] pl-3">
                    <p className="font-medium capitalize">
                      {event.from_status?.replaceAll("_", " ") ?? "Created"} →{" "}
                      {event.to_status.replaceAll("_", " ")}
                    </p>
                    <p className="text-sm text-[var(--color-text-secondary)]">
                      {formatDate(event.transitioned_at)}
                      {event.transition_reason ? ` · ${event.transition_reason}` : ""}
                    </p>
                  </li>
                ))}
              </ol>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">
                No status changes have been recorded.
              </p>
            )}
          </section>
        </div>
      ) : null}
    </PageFrame>
  );
}
