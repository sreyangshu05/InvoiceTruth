import { useCallback, useEffect, useMemo, useState } from "react";
import { Download, FileText, RefreshCw, Search } from "lucide-react";
import { useSearchParams } from "react-router";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";

type HistoryTab = "invoices" | "payments" | "methods" | "ledger";
type Invoice = {
  id: string;
  invoice_number: string;
  status: string;
  issue_date: string;
  due_date: string;
  currency: string;
  total_amount: string;
  amount_due: string;
  pdf_url: string | null;
};
type Payment = {
  id: string;
  status: string;
  amount: string;
  currency: string;
  provider: string;
  initiated_at: string;
  failure_message: string | null;
};
type PaymentMethod = {
  id: string;
  type: string;
  brand: string | null;
  last4: string | null;
  bank_name: string | null;
  is_default: boolean;
  status: string;
  expiry_month: number | null;
  expiry_year: number | null;
};
const tabs: Array<{ id: HistoryTab; label: string }> = [
  { id: "invoices", label: "Invoices" },
  { id: "payments", label: "Payments" },
  { id: "methods", label: "Payment methods" },
  { id: "ledger", label: "Ledger" },
];
const money = (amount: string, currency: string) => {
  const value = Number(amount);
  return Number.isFinite(value)
    ? new Intl.NumberFormat(undefined, { style: "currency", currency }).format(value)
    : `${amount} ${currency}`;
};

export const BillingHistoryPage = () => {
  const { activeOrganization } = useOrganization();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedTab = searchParams.get("tab");
  const [activeTab, setActiveTab] = useState<HistoryTab>(
    requestedTab === "payment-methods"
      ? "methods"
      : tabs.some((tab) => tab.id === requestedTab)
        ? (requestedTab as HistoryTab)
        : "invoices",
  );
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [methods, setMethods] = useState<PaymentMethod[]>([]);
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const tabLabel = useMemo(
    () => tabs.find((tab) => tab.id === activeTab)?.label ?? "Invoices",
    [activeTab],
  );

  const load = useCallback(
    async (tab: HistoryTab) => {
      setLoading(true);
      setError("");
      try {
        if (tab === "invoices") {
          const { data } = await apiClient.get<{ invoices: Invoice[] }>("/billing/invoices", {
            params: { limit: 100, offset: 0 },
          });
          setInvoices(data.invoices);
        } else if (tab === "payments") {
          if (!activeOrganization) return;
          const { data } = await apiClient.get<Payment[]>(
            `/billing/billing-accounts/${activeOrganization.id}/payments`,
          );
          setPayments(data);
        } else if (tab === "methods") {
          const { data } = await apiClient.get<PaymentMethod[]>("/billing/payment-methods");
          setMethods(data);
        } else {
          setError("The ledger endpoint is restricted to billing administrators.");
        }
      } catch (cause) {
        const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
          ?.detail;
        setError(
          detail ||
            `${tabLabel} could not be loaded. Check your billing permissions and try again.`,
        );
      } finally {
        setLoading(false);
      }
    },
    [activeOrganization, tabLabel],
  );
  useEffect(() => {
    void load(activeTab);
  }, [activeTab, load]);

  const selectTab = (tab: HistoryTab) => {
    setActiveTab(tab);
    setSearchParams(tab === "invoices" ? {} : { tab: tab === "methods" ? "payment-methods" : tab });
  };
  const setDefault = async (method: PaymentMethod) => {
    setBusy(method.id);
    setError("");
    setNotice("");
    try {
      const { data } = await apiClient.post<PaymentMethod>(
        `/billing/payment-methods/${method.id}/set-default`,
      );
      setMethods((items) => items.map((item) => ({ ...item, is_default: item.id === data.id })));
      setNotice("Default payment method updated.");
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(detail || "Could not update the default payment method.");
    } finally {
      setBusy("");
    }
  };
  const removeMethod = async (method: PaymentMethod) => {
    if (!window.confirm("Remove this saved payment method?")) return;
    setBusy(method.id);
    setError("");
    setNotice("");
    try {
      await apiClient.delete(`/billing/payment-methods/${method.id}`);
      setMethods((items) => items.filter((item) => item.id !== method.id));
      setNotice("Payment method removed.");
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(detail || "Could not remove the payment method.");
    } finally {
      setBusy("");
    }
  };
  const visibleInvoices = invoices.filter((item) =>
    `${item.invoice_number} ${item.status}`.toLowerCase().includes(query.toLowerCase()),
  );
  const visiblePayments = payments.filter((item) =>
    `${item.status} ${item.provider} ${item.id}`.toLowerCase().includes(query.toLowerCase()),
  );
  const exportCsv = () => {
    const rows =
      activeTab === "invoices"
        ? visibleInvoices.map((x) => [
            x.invoice_number,
            x.status,
            x.issue_date,
            x.due_date,
            x.currency,
            x.total_amount,
          ])
        : visiblePayments.map((x) => [
            x.id,
            x.status,
            x.initiated_at,
            x.currency,
            x.amount,
            x.provider,
          ]);
    if (!rows.length) return;
    const csv = [
      activeTab === "invoices"
        ? ["invoice", "status", "issued", "due", "currency", "amount"]
        : ["payment", "status", "initiated", "currency", "amount", "provider"],
      ...rows,
    ]
      .map((row) => row.map((value) => `"${String(value).replaceAll('"', '""')}"`).join(","))
      .join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `billing-${activeTab}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  return (
    <main className="mx-auto max-w-7xl space-y-6 p-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Billing</p>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">Billing history</h1>
        <p className="mt-2 text-gray-600">
          Live invoices, payment activity, and saved methods for this workspace.
        </p>
      </header>
      <nav
        className="flex flex-wrap gap-2 border-b border-gray-200"
        aria-label="Billing history sections"
      >
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => selectTab(tab.id)}
            aria-current={activeTab === tab.id ? "page" : undefined}
            className={`border-b-2 px-4 py-3 text-sm font-medium ${activeTab === tab.id ? "border-blue-700 text-blue-800" : "border-transparent text-gray-600 hover:text-gray-900"}`}
          >
            {tab.label}
          </button>
        ))}
      </nav>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </p>
      )}
      {notice && (
        <p
          role="status"
          className="rounded-lg border border-green-200 bg-green-50 p-4 text-sm text-green-800"
        >
          {notice}
        </p>
      )}
      <section className="rounded-xl border border-gray-200 bg-white p-5 shadow-sm">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h2 className="text-lg font-semibold text-gray-900">{tabLabel}</h2>
            <p className="mt-1 text-sm text-gray-600">Records returned by the billing service.</p>
          </div>
          <div className="flex flex-wrap gap-2">
            <label className="relative">
              <span className="sr-only">Search {tabLabel.toLowerCase()}</span>
              <Search
                className="absolute left-3 top-2.5 h-4 w-4 text-gray-400"
                aria-hidden="true"
              />
              <input
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Search records"
                className="rounded-lg border border-gray-300 py-2 pl-9 pr-3 text-sm"
              />
            </label>
            <button
              type="button"
              onClick={() => void load(activeTab)}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700 disabled:opacity-50"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
              Refresh
            </button>
            {(activeTab === "invoices" || activeTab === "payments") && (
              <button
                type="button"
                onClick={exportCsv}
                className="inline-flex items-center gap-2 rounded-lg border border-gray-300 px-3 py-2 text-sm text-gray-700"
              >
                <Download className="h-4 w-4" />
                Export CSV
              </button>
            )}
          </div>
        </div>
        {loading ? (
          <p role="status" className="mt-8 p-8 text-center text-sm text-gray-600">
            Loading billing records…
          </p>
        ) : activeTab === "invoices" ? (
          visibleInvoices.length ? (
            <div className="mt-5 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-gray-500">
                  <tr>
                    <th className="py-2">Invoice</th>
                    <th className="py-2">Issued</th>
                    <th className="py-2">Due</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Total due</th>
                    <th className="py-2">Document</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleInvoices.map((invoice) => (
                    <tr key={invoice.id} className="border-t">
                      <td className="py-3 font-medium text-gray-900">{invoice.invoice_number}</td>
                      <td className="py-3">{invoice.issue_date}</td>
                      <td className="py-3">{invoice.due_date}</td>
                      <td className="py-3 capitalize">{invoice.status.replaceAll("_", " ")}</td>
                      <td className="py-3">{money(invoice.amount_due, invoice.currency)}</td>
                      <td className="py-3">
                        {invoice.pdf_url ? (
                          <a
                            className="text-blue-700 underline"
                            href={invoice.pdf_url}
                            target="_blank"
                            rel="noreferrer"
                          >
                            Open PDF
                          </a>
                        ) : (
                          "—"
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty label="invoices" />
          )
        ) : activeTab === "payments" ? (
          visiblePayments.length ? (
            <div className="mt-5 overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="text-xs uppercase text-gray-500">
                  <tr>
                    <th className="py-2">Initiated</th>
                    <th className="py-2">Provider</th>
                    <th className="py-2">Status</th>
                    <th className="py-2">Amount</th>
                    <th className="py-2">Details</th>
                  </tr>
                </thead>
                <tbody>
                  {visiblePayments.map((payment) => (
                    <tr key={payment.id} className="border-t">
                      <td className="py-3">{new Date(payment.initiated_at).toLocaleString()}</td>
                      <td className="py-3 capitalize">{payment.provider}</td>
                      <td className="py-3 capitalize">{payment.status.replaceAll("_", " ")}</td>
                      <td className="py-3">{money(payment.amount, payment.currency)}</td>
                      <td className="py-3">{payment.failure_message || payment.id}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <Empty label="payments" />
          )
        ) : activeTab === "methods" ? (
          methods.length ? (
            <ul className="mt-5 divide-y">
              {methods.map((method) => (
                <li
                  key={method.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div>
                    <p className="font-medium capitalize text-gray-900">
                      {method.brand ?? method.bank_name ?? method.type}
                      {method.last4 ? ` ending in ${method.last4}` : ""}
                      {method.is_default && (
                        <span className="ml-2 rounded-full bg-green-50 px-2 py-1 text-xs text-green-800">
                          Default
                        </span>
                      )}
                    </p>
                    <p className="mt-1 text-sm capitalize text-gray-600">
                      {method.type} · {method.status}
                      {method.expiry_month && method.expiry_year
                        ? ` · Expires ${method.expiry_month}/${method.expiry_year}`
                        : ""}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    {!method.is_default && (
                      <button
                        disabled={busy === method.id}
                        onClick={() => void setDefault(method)}
                        className="rounded-lg border px-3 py-2 text-sm text-gray-700 disabled:opacity-50"
                      >
                        Set default
                      </button>
                    )}
                    <button
                      disabled={busy === method.id}
                      onClick={() => void removeMethod(method)}
                      className="rounded-lg border border-red-200 px-3 py-2 text-sm text-red-700 disabled:opacity-50"
                    >
                      Remove
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          ) : (
            <Empty label="payment methods" />
          )
        ) : (
          <div className="mt-8 rounded-lg border border-dashed border-gray-300 px-6 py-12 text-center">
            <FileText className="mx-auto h-9 w-9 text-gray-400" />
            <h3 className="mt-3 font-semibold text-gray-900">Billing ledger</h3>
            <p className="mx-auto mt-1 max-w-lg text-sm text-gray-600">
              Ledger entries are available to billing administrators through AdminControl.
            </p>
          </div>
        )}
      </section>
    </main>
  );
};

function Empty({ label }: { label: string }) {
  return (
    <div className="mt-8 rounded-lg border border-dashed border-gray-300 px-6 py-12 text-center">
      <FileText className="mx-auto h-9 w-9 text-gray-400" aria-hidden="true" />
      <h3 className="mt-3 font-semibold text-gray-900">No {label} found</h3>
      <p className="mx-auto mt-1 max-w-lg text-sm text-gray-600">
        There are no {label} records for this workspace, or none match the current search.
      </p>
    </div>
  );
}

export default BillingHistoryPage;
