import { type FormEvent, useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";
import { Button } from "@/components/ui/Button";

type Obligation = {
  id: string;
  obligation_number: string;
  source_type: string;
  counterparty_name: string | null;
  currency: string;
  original_amount: string;
  outstanding_amount: string;
  obligation_date: string;
  due_date: string | null;
  status: string;
  description: string | null;
};

type ObligationList = { obligations: Obligation[]; total: number; page: number; page_size: number };

export function PaymentObligationsPage() {
  const { orgSlug = "", obligationId } = useParams();
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<ObligationList | null>(null);
  const [obligation, setObligation] = useState<Obligation | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    obligation_number: "",
    source_type: "manual",
    counterparty_name: "",
    currency: "USD",
    original_amount: "",
    obligation_date: new Date().toISOString().slice(0, 10),
    due_date: "",
    description: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (obligationId && obligationId !== "new") {
        const response = await apiClient.get<Obligation>(`/payments/obligations/${obligationId}`);
        setObligation(response.data);
      } else if (!obligationId) {
        const query = new URLSearchParams({ page: "1", page_size: "100" });
        if (searchParams.get("overdue_only") === "true") query.set("overdue_only", "true");
        const response = await apiClient.get<ObligationList>(`/payments/obligations?${query}`);
        setData(response.data);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load payment obligations.");
    } finally {
      setLoading(false);
    }
  }, [obligationId, searchParams]);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const response = await apiClient.post<Obligation>("/payments/obligations", {
        ...form,
        source_type: form.source_type,
        obligation_date: new Date(`${form.obligation_date}T00:00:00Z`).toISOString(),
        due_date: form.due_date ? new Date(`${form.due_date}T00:00:00Z`).toISOString() : null,
        counterparty_name: form.counterparty_name || null,
        description: form.description || null,
      });
      navigate(`/t/${orgSlug}/payments/obligations/${response.data.id}`);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not create the obligation.");
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState label="Loading payment obligations" />;
  if (error && !data && !obligation && obligationId)
    return (
      <ErrorState title="Obligation unavailable" description={error} onRetry={() => void load()} />
    );

  return (
    <PageFrame
      breadcrumb={[{ label: "PayMatch", to: `/t/${orgSlug}/payments` }, { label: "Obligations" }]}
      title={obligationId ? "Payment obligation" : "Payment obligations"}
      description="Track amounts owed, due dates, and payment status for this organization."
    >
      {error && (
        <p
          role="alert"
          className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm text-[var(--color-blocking-text)]"
        >
          {error}
        </p>
      )}
      {!obligationId && !data && (
        <ErrorState
          title="Obligations unavailable"
          description={error ?? "Could not load obligations."}
          onRetry={() => void load()}
        />
      )}
      {!obligationId && data && (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-[var(--color-text-secondary)]">
              {data.total} obligation{data.total === 1 ? "" : "s"}
            </p>
            <Link to={`/t/${orgSlug}/payments/obligations/new`}>
              <Button disabled={!capabilitiesLoading && !capabilities.has("payment.manage")}>
                New obligation
              </Button>
            </Link>
          </div>
          {data.obligations.length ? (
            <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
              <table className="w-full text-left text-sm">
                <thead className="bg-[var(--color-surface-subtle)] text-xs uppercase text-[var(--color-text-secondary)]">
                  <tr>
                    <th className="p-3">Reference</th>
                    <th className="p-3">Counterparty</th>
                    <th className="p-3">Due date</th>
                    <th className="p-3 text-right">Original</th>
                    <th className="p-3 text-right">Outstanding</th>
                    <th className="p-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {data.obligations.map((row) => (
                    <tr key={row.id}>
                      <td className="p-3">
                        <Link
                          className="font-medium text-[var(--color-action)] hover:underline"
                          to={`/t/${orgSlug}/payments/obligations/${row.id}`}
                        >
                          {row.obligation_number}
                        </Link>
                      </td>
                      <td className="p-3">{row.counterparty_name ?? "—"}</td>
                      <td className="p-3">{row.due_date ? formatDate(row.due_date) : "—"}</td>
                      <td className="p-3 text-right">
                        {formatCurrency(row.original_amount, row.currency)}
                      </td>
                      <td className="p-3 text-right font-medium">
                        {formatCurrency(row.outstanding_amount, row.currency)}
                      </td>
                      <td className="p-3 capitalize">{row.status.replaceAll("_", " ")}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="rounded-[var(--radius-lg)] border border-dashed border-[var(--color-border)] bg-[var(--color-surface)] p-10 text-center">
              <h2 className="font-semibold">No obligations recorded</h2>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                Create an obligation to begin tracking what is due.
              </p>
            </div>
          )}
        </>
      )}
      {obligationId && obligation && (
        <section className="max-w-3xl rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold">{obligation.obligation_number}</h2>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                {obligation.counterparty_name ?? "Counterparty not specified"}
              </p>
            </div>
            <span className="rounded-full bg-[var(--color-surface-subtle)] px-3 py-1 text-sm capitalize">
              {obligation.status.replaceAll("_", " ")}
            </span>
          </div>
          <dl className="mt-6 grid gap-4 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Original amount</dt>
              <dd className="mt-1 font-mono text-lg">
                {formatCurrency(obligation.original_amount, obligation.currency)}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Outstanding amount</dt>
              <dd className="mt-1 font-mono text-lg">
                {formatCurrency(obligation.outstanding_amount, obligation.currency)}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Obligation date</dt>
              <dd className="mt-1">{formatDate(obligation.obligation_date)}</dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Due date</dt>
              <dd className="mt-1">
                {obligation.due_date ? formatDate(obligation.due_date) : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Source</dt>
              <dd className="mt-1 capitalize">{obligation.source_type.replaceAll("_", " ")}</dd>
            </div>
          </dl>
          {obligation.description && <p className="mt-4">{obligation.description}</p>}
          <Link className="mt-6 inline-block" to={`/t/${orgSlug}/payments/obligations`}>
            <Button variant="outline">Back to obligations</Button>
          </Link>
        </section>
      )}
      {obligationId === "new" && (
        <form
          onSubmit={create}
          className="max-w-2xl space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        >
          <label className="block text-sm">
            Obligation number
            <input
              required
              maxLength={64}
              value={form.obligation_number}
              onChange={(e) => setForm({ ...form, obligation_number: e.target.value })}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Source type
              <select
                value={form.source_type}
                onChange={(e) => setForm({ ...form, source_type: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              >
                {[
                  "manual",
                  "purchase_invoice",
                  "purchase_order",
                  "expense",
                  "contract",
                  "recurring",
                ].map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Counterparty
              <input
                value={form.counterparty_name}
                onChange={(e) => setForm({ ...form, counterparty_name: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Amount
              <input
                required
                type="number"
                min="0"
                step="0.01"
                value={form.original_amount}
                onChange={(e) => setForm({ ...form, original_amount: e.target.value })}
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
              Obligation date
              <input
                required
                type="date"
                value={form.obligation_date}
                onChange={(e) => setForm({ ...form, obligation_date: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
            <label className="block text-sm">
              Due date
              <input
                type="date"
                value={form.due_date}
                onChange={(e) => setForm({ ...form, due_date: e.target.value })}
                className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
              />
            </label>
          </div>
          <label className="block text-sm">
            Description
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              className="mt-1 block w-full rounded border border-[var(--color-border)] px-3 py-2"
            />
          </label>
          <div className="flex justify-end gap-2">
            <Link to={`/t/${orgSlug}/payments/obligations`}>
              <Button type="button" variant="outline">
                Cancel
              </Button>
            </Link>
            <Button
              type="submit"
              disabled={saving || capabilitiesLoading || !capabilities.has("payment.manage")}
            >
              {saving ? "Saving…" : "Create obligation"}
            </Button>
          </div>
        </form>
      )}
    </PageFrame>
  );
}
