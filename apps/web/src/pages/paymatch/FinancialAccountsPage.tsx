import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatCurrency, formatDate } from "@/lib/format";

type FinancialAccount = {
  id: string;
  name: string;
  account_type: string;
  currency: string;
  institution_name: string | null;
  account_number_masked: string | null;
  current_balance: string;
  available_balance: string;
  status: string;
  purpose: string | null;
  auto_reconcile_enabled: boolean;
  is_default_for_currency: boolean;
  notes: string | null;
};
type AccountList = { accounts: FinancialAccount[]; total: number; page: number; page_size: number };
type BalanceHistory = {
  id: string;
  balance_date: string;
  balance_amount: string;
  available_amount: string;
  source: string;
  source_reference: string | null;
};
const fieldClass =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const errorText = (cause: unknown, fallback: string) =>
  cause instanceof Error ? cause.message : fallback;

export function FinancialAccountsPage({ createMode = false }: { createMode?: boolean }) {
  const { orgSlug = "", accountId } = useParams();
  const navigate = useNavigate();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<AccountList | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    account_type: "bank",
    currency: "USD",
    institution_name: "",
    account_number_masked: "",
    opening_balance: "0",
  });
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await apiClient.get<AccountList>("/payments/accounts?page=1&page_size=200");
      setData(response.data);
    } catch (cause) {
      setError(errorText(cause, "Could not load financial accounts."));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    if (!accountId) void load();
    else setLoading(false);
  }, [accountId, load]);
  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const response = await apiClient.post<FinancialAccount>("/payments/accounts", {
        ...form,
        institution_name: form.institution_name || null,
        account_number_masked: form.account_number_masked || null,
        opening_balance: form.opening_balance,
        opening_balance_date: new Date().toISOString(),
      });
      navigate(`/t/${orgSlug}/payments/accounts/${response.data.id}`);
    } catch (cause) {
      setError(errorText(cause, "Could not create the account."));
    } finally {
      setSaving(false);
    }
  };
  if (accountId && !createMode)
    return <FinancialAccountDetailPage accountId={accountId} orgSlug={orgSlug} />;
  if (loading) return <LoadingState label="Loading financial accounts" />;
  if (error && !data)
    return (
      <ErrorState title="Accounts unavailable" description={error} onRetry={() => void load()} />
    );
  return (
    <PageFrame
      breadcrumb={[
        { label: "PayMatch", to: `/t/${orgSlug}/payments` },
        { label: "Financial accounts" },
      ]}
      title={createMode ? "Add financial account" : "Financial accounts"}
      description="Manage accounts used for statement imports, payment execution, and reconciliation."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      {createMode ? (
        <form
          onSubmit={create}
          className="max-w-2xl space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        >
          <label className="block text-sm">
            Account name
            <input
              required
              maxLength={255}
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              className={fieldClass}
            />
          </label>
          <div className="grid gap-4 sm:grid-cols-2">
            <label className="block text-sm">
              Type
              <select
                value={form.account_type}
                onChange={(event) => setForm({ ...form, account_type: event.target.value })}
                className={fieldClass}
              >
                {["bank", "payment_gateway", "cash", "digital_wallet", "credit_card", "other"].map(
                  (type) => (
                    <option key={type}>{type}</option>
                  ),
                )}
              </select>
            </label>
            <label className="block text-sm">
              Currency
              <input
                required
                minLength={3}
                maxLength={3}
                value={form.currency}
                onChange={(event) =>
                  setForm({ ...form, currency: event.target.value.toUpperCase() })
                }
                className={`${fieldClass} uppercase`}
              />
            </label>
          </div>
          <label className="block text-sm">
            Institution
            <input
              value={form.institution_name}
              onChange={(event) => setForm({ ...form, institution_name: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Masked account number
            <input
              placeholder="•••• 1234"
              maxLength={32}
              value={form.account_number_masked}
              onChange={(event) => setForm({ ...form, account_number_masked: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Opening balance
            <input
              type="number"
              min="0"
              step="0.01"
              value={form.opening_balance}
              onChange={(event) => setForm({ ...form, opening_balance: event.target.value })}
              className={fieldClass}
            />
          </label>
          <div className="flex justify-end gap-2">
            <Link to={`/t/${orgSlug}/payments/accounts`}>
              <Button variant="outline" type="button">
                Cancel
              </Button>
            </Link>
            <Button
              type="submit"
              disabled={saving || capabilitiesLoading || !capabilities.has("financial.adjust")}
            >
              {saving ? "Saving…" : "Add account"}
            </Button>
          </div>
        </form>
      ) : (
        <>
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-[var(--color-text-secondary)]">
              {data?.total ?? 0} accounts
            </p>
            <Link to={`/t/${orgSlug}/payments/accounts/new`}>
              <Button disabled={capabilitiesLoading || !capabilities.has("financial.adjust")}>
                Add account
              </Button>
            </Link>
          </div>
          {data?.accounts.length ? (
            <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
              <table className="w-full text-left text-sm">
                <thead className="bg-[var(--color-surface-subtle)] text-xs uppercase">
                  <tr>
                    <th className="p-3">Account</th>
                    <th className="p-3">Institution</th>
                    <th className="p-3">Type</th>
                    <th className="p-3">Number</th>
                    <th className="p-3 text-right">Current balance</th>
                    <th className="p-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {data.accounts.map((account) => (
                    <tr key={account.id}>
                      <td className="p-3 font-medium">
                        <Link
                          className="underline"
                          to={`/t/${orgSlug}/payments/accounts/${account.id}`}
                        >
                          {account.name}
                        </Link>
                      </td>
                      <td className="p-3">{account.institution_name ?? "—"}</td>
                      <td className="p-3 capitalize">
                        {account.account_type.replaceAll("_", " ")}
                      </td>
                      <td className="p-3 font-mono">{account.account_number_masked ?? "—"}</td>
                      <td className="p-3 text-right font-mono">
                        {formatCurrency(account.current_balance, account.currency)}
                      </td>
                      <td className="p-3 capitalize">{account.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="rounded-[var(--radius-lg)] border border-dashed border-[var(--color-border)] bg-[var(--color-surface)] p-10 text-center">
              <h2 className="font-semibold">No financial accounts yet</h2>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                Add an account before importing statements or starting reconciliation.
              </p>
            </div>
          )}
        </>
      )}
    </PageFrame>
  );
}

function FinancialAccountDetailPage({
  accountId,
  orgSlug,
}: {
  accountId: string;
  orgSlug: string;
}) {
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [account, setAccount] = useState<FinancialAccount | null>(null);
  const [history, setHistory] = useState<BalanceHistory[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [form, setForm] = useState({
    name: "",
    institution_name: "",
    account_number_masked: "",
    status: "active",
    purpose: "operating",
    auto_reconcile_enabled: true,
    is_default_for_currency: false,
    notes: "",
  });
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [accountResponse, historyResponse] = await Promise.all([
        apiClient.get<FinancialAccount>(`/payments/accounts/${accountId}`),
        apiClient.get<BalanceHistory[]>(`/payments/accounts/${accountId}/balance-history`),
      ]);
      setAccount(accountResponse.data);
      setHistory(historyResponse.data);
      setForm({
        name: accountResponse.data.name,
        institution_name: accountResponse.data.institution_name ?? "",
        account_number_masked: accountResponse.data.account_number_masked ?? "",
        status: accountResponse.data.status,
        purpose: accountResponse.data.purpose ?? "operating",
        auto_reconcile_enabled: accountResponse.data.auto_reconcile_enabled,
        is_default_for_currency: accountResponse.data.is_default_for_currency,
        notes: accountResponse.data.notes ?? "",
      });
    } catch (cause) {
      setError(errorText(cause, "Could not load account details."));
    } finally {
      setLoading(false);
    }
  }, [accountId]);
  useEffect(() => {
    void load();
  }, [load]);
  const update = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      await apiClient.patch(`/payments/accounts/${accountId}`, {
        ...form,
        institution_name: form.institution_name || null,
        account_number_masked: form.account_number_masked || null,
        purpose: form.purpose || null,
        notes: form.notes || null,
      });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not update the account."));
    } finally {
      setSaving(false);
    }
  };
  if (loading) return <LoadingState label="Loading account history" />;
  if (error && !account)
    return (
      <ErrorState title="Account unavailable" description={error} onRetry={() => void load()} />
    );
  if (!account) return null;
  return (
    <PageFrame
      breadcrumb={[
        { label: "PayMatch", to: `/t/${orgSlug}/payments` },
        { label: "Financial accounts", to: `/t/${orgSlug}/payments/accounts` },
        { label: account.name },
      ]}
      title={account.name}
      description="Review account balances, reconciliation settings, and balance history."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.2fr)_minmax(320px,1fr)]">
        <section className="grid gap-4 sm:grid-cols-2">
          <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <p className="text-sm text-[var(--color-text-secondary)]">Current balance</p>
            <p className="mt-2 text-2xl font-semibold">
              {formatCurrency(account.current_balance, account.currency)}
            </p>
          </div>
          <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <p className="text-sm text-[var(--color-text-secondary)]">Available balance</p>
            <p className="mt-2 text-2xl font-semibold">
              {formatCurrency(account.available_balance, account.currency)}
            </p>
          </div>
          <div className="overflow-x-auto rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5 sm:col-span-2">
            <h2 className="mb-3 text-lg font-semibold">Balance history</h2>
            {history.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2">Date</th>
                    <th className="py-2">Source</th>
                    <th className="py-2 text-right">Balance</th>
                    <th className="py-2 text-right">Available</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {history.map((row) => (
                    <tr key={row.id}>
                      <td className="py-3">{formatDate(row.balance_date)}</td>
                      <td className="py-3">
                        {row.source}
                        {row.source_reference ? ` · ${row.source_reference}` : ""}
                      </td>
                      <td className="py-3 text-right font-mono">
                        {formatCurrency(row.balance_amount, account.currency)}
                      </td>
                      <td className="py-3 text-right font-mono">
                        {formatCurrency(row.available_amount, account.currency)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-5 text-sm text-[var(--color-text-secondary)]">
                No balance history has been recorded.
              </p>
            )}
          </div>
        </section>
        <form
          onSubmit={update}
          className="h-fit space-y-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        >
          <h2 className="text-lg font-semibold">Account settings</h2>
          <label className="block text-sm">
            Name
            <input
              required
              maxLength={255}
              value={form.name}
              onChange={(event) => setForm({ ...form, name: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Institution
            <input
              value={form.institution_name}
              onChange={(event) => setForm({ ...form, institution_name: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Masked number
            <input
              maxLength={32}
              value={form.account_number_masked}
              onChange={(event) => setForm({ ...form, account_number_masked: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Status
            <select
              value={form.status}
              onChange={(event) => setForm({ ...form, status: event.target.value })}
              className={fieldClass}
            >
              <option value="active">Active</option>
              <option value="inactive">Inactive</option>
              <option value="frozen">Frozen</option>
              <option value="closed">Closed</option>
            </select>
          </label>
          <label className="block text-sm">
            Purpose
            <select
              value={form.purpose}
              onChange={(event) => setForm({ ...form, purpose: event.target.value })}
              className={fieldClass}
            >
              {["operating", "payroll", "tax", "savings", "investment", "escrow", "other"].map(
                (purpose) => (
                  <option key={purpose}>{purpose}</option>
                ),
              )}
            </select>
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.auto_reconcile_enabled}
              onChange={(event) =>
                setForm({ ...form, auto_reconcile_enabled: event.target.checked })
              }
            />
            Enable auto reconciliation
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              checked={form.is_default_for_currency}
              onChange={(event) =>
                setForm({ ...form, is_default_for_currency: event.target.checked })
              }
            />
            Default for this currency
          </label>
          <label className="block text-sm">
            Notes
            <textarea
              value={form.notes}
              onChange={(event) => setForm({ ...form, notes: event.target.value })}
              className={fieldClass}
              rows={3}
            />
          </label>
          <Button
            type="submit"
            disabled={saving || capabilitiesLoading || !capabilities.has("financial.adjust")}
          >
            {saving ? "Saving…" : "Save settings"}
          </Button>
        </form>
      </div>
    </PageFrame>
  );
}
