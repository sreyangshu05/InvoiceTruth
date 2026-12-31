import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams, useSearchParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";

type PurchaseOrder = {
  id: string;
  po_number: string;
  supplier_id: string;
  supplier_name: string;
  status: string;
  currency: string;
  total_amount: string;
  issue_date: string;
  delivery_date: string | null;
  items_count: number;
};
type Invoice = {
  id: string;
  document_id: string;
  invoice_number: string;
  supplier_id: string;
  supplier_name: string;
  invoice_date: string;
  due_date: string | null;
  currency: string;
  total_amount: string;
  status: string;
  verification_status: string | null;
  matched_po_id: string | null;
  match_status: string | null;
};
type Entity = { id: string; legal_name: string; roles: string[] };
type Finding = {
  id: string;
  purchase_order_id: string;
  finding_type: string;
  severity: string;
  title: string;
  description: string;
  expected_value: string | null;
  actual_value: string | null;
  resolved_at: string | null;
  resolution_type: string | null;
  resolution_note: string | null;
};
type InvoiceDocument = { id: string; filename: string; created_at: string };
type List<T> = { items: T[]; total: number; limit: number; offset: number };
const fieldClass =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const cardClass =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const errorText = (cause: unknown, fallback: string) =>
  cause instanceof Error ? cause.message : fallback;

export function PurchaseVerifyPage() {
  const { orgSlug = "" } = useParams();
  const [searchParams, setSearchParams] = useSearchParams();
  const requestedInvoiceId = searchParams.get("invoice");
  const requestedPurchaseOrderId = searchParams.get("purchaseOrder");
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const canManage = capabilities.has("procurement.manage");
  const [orders, setOrders] = useState<List<PurchaseOrder> | null>(null);
  const [invoices, setInvoices] = useState<List<Invoice> | null>(null);
  const [suppliers, setSuppliers] = useState<Entity[]>([]);
  const [invoiceDocuments, setInvoiceDocuments] = useState<InvoiceDocument[]>([]);
  const [findings, setFindings] = useState<Record<string, Finding[]>>({});
  const [expandedInvoice, setExpandedInvoice] = useState<string | null>(null);
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [form, setForm] = useState({
    po_number: "",
    supplier_id: "",
    currency: "USD",
    delivery_date: "",
    description: "",
    quantity: "1",
    unit_price: "0",
    tax_rate: "0",
  });
  const [invoiceForm, setInvoiceForm] = useState({
    document_id: "",
    supplier_id: "",
    invoice_number: "",
    invoice_date: new Date().toISOString().slice(0, 10),
    due_date: "",
    currency: "USD",
    subtotal: "0",
    tax_amount: "0",
    discount_amount: "0",
    total_amount: "0",
    po_reference: "",
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const activeExpandedInvoice = requestedInvoiceId ?? expandedInvoice;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [orderResponse, invoiceResponse, entityResponse, documentResponse] = await Promise.all([
        apiClient.get<List<PurchaseOrder>>("/procurement/purchase-orders?limit=100&offset=0"),
        apiClient.get<List<Invoice>>("/procurement/invoices?limit=100&offset=0"),
        apiClient.get<List<Entity>>("/entitylink/entities?limit=100&offset=0"),
        apiClient.get<{ items: InvoiceDocument[] }>("/procurement/invoice-documents"),
      ]);
      setOrders(orderResponse.data);
      setInvoices(invoiceResponse.data);
      setSuppliers(
        entityResponse.data.items.filter((entity) =>
          entity.roles.some((role) => role === "supplier" || role === "both"),
        ),
      );
      setInvoiceDocuments(documentResponse.data.items);
    } catch (cause) {
      setError(errorText(cause, "Could not load procurement data."));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (
      !requestedInvoiceId ||
      !invoices ||
      invoices.items.some((item) => item.id === requestedInvoiceId)
    )
      return;
    let active = true;
    apiClient
      .get<List<Invoice>>(
        `/procurement/invoices?invoice_id=${encodeURIComponent(requestedInvoiceId)}&limit=1&offset=0`,
      )
      .then((response) => {
        if (active && response.data.items.length) {
          setInvoices((current) => {
            if (!current || current.items.some((item) => item.id === requestedInvoiceId))
              return current;
            return { ...current, items: [...current.items, ...response.data.items] };
          });
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(errorText(cause, "Could not open the selected invoice."));
      });
    return () => {
      active = false;
    };
  }, [invoices, requestedInvoiceId]);

  useEffect(() => {
    if (
      !requestedPurchaseOrderId ||
      !orders ||
      orders.items.some((item) => item.id === requestedPurchaseOrderId)
    )
      return;
    let active = true;
    apiClient
      .get<List<PurchaseOrder>>(
        `/procurement/purchase-orders?purchase_order_id=${encodeURIComponent(requestedPurchaseOrderId)}&limit=1&offset=0`,
      )
      .then((response) => {
        if (active && response.data.items.length) {
          setOrders((current) => {
            if (!current || current.items.some((item) => item.id === requestedPurchaseOrderId))
              return current;
            return { ...current, items: [...current.items, ...response.data.items] };
          });
        }
      })
      .catch((cause: unknown) => {
        if (active) setError(errorText(cause, "Could not open the selected purchase order."));
      });
    return () => {
      active = false;
    };
  }, [orders, requestedPurchaseOrderId]);

  useEffect(() => {
    if (
      !requestedPurchaseOrderId ||
      !orders?.items.some((item) => item.id === requestedPurchaseOrderId)
    )
      return;
    const row = document.getElementById(`purchase-order-${requestedPurchaseOrderId}`);
    row?.scrollIntoView?.({ block: "center" });
    row?.focus({ preventScroll: true });
  }, [orders, requestedPurchaseOrderId]);

  const createOrder = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy("create");
    setError(null);
    try {
      await apiClient.post("/procurement/purchase-orders", {
        po_number: form.po_number.trim(),
        supplier_id: form.supplier_id,
        currency: form.currency,
        delivery_date: form.delivery_date
          ? new Date(`${form.delivery_date}T12:00:00`).toISOString()
          : null,
        items: [
          {
            description: form.description.trim(),
            quantity: form.quantity,
            unit_price: form.unit_price,
            tax_rate: form.tax_rate,
          },
        ],
      });
      setForm({
        ...form,
        po_number: "",
        description: "",
        quantity: "1",
        unit_price: "0",
        tax_rate: "0",
      });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not create the purchase order."));
    } finally {
      setBusy(null);
    }
  };

  const submitOrder = async (order: PurchaseOrder) => {
    setBusy(order.id);
    setError(null);
    try {
      await apiClient.post(`/procurement/purchase-orders/${order.id}/submit`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not submit the purchase order."));
    } finally {
      setBusy(null);
    }
  };

  const registerInvoice = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy("invoice-create");
    setError(null);
    try {
      await apiClient.post("/procurement/invoices", {
        ...invoiceForm,
        invoice_date: new Date(`${invoiceForm.invoice_date}T12:00:00`).toISOString(),
        due_date: invoiceForm.due_date
          ? new Date(`${invoiceForm.due_date}T12:00:00`).toISOString()
          : null,
        po_reference: invoiceForm.po_reference || null,
      });
      setInvoiceForm({ ...invoiceForm, document_id: "", invoice_number: "", po_reference: "" });
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not register this invoice."));
    } finally {
      setBusy(null);
    }
  };

  const toggleFindings = async (invoice: Invoice) => {
    const currentExpanded = requestedInvoiceId ?? expandedInvoice;
    if (currentExpanded === invoice.id) {
      setExpandedInvoice(null);
      if (requestedInvoiceId) {
        setSearchParams(
          (current) => {
            const next = new URLSearchParams(current);
            next.delete("invoice");
            return next;
          },
          { replace: true },
        );
      }
      return;
    }
    if (requestedInvoiceId) {
      setSearchParams(
        (current) => {
          const next = new URLSearchParams(current);
          next.delete("invoice");
          return next;
        },
        { replace: true },
      );
    }
    setExpandedInvoice(invoice.id);
    if (findings[invoice.id]) return;
    setBusy(invoice.id);
    setError(null);
    try {
      const response = await apiClient.get<{ items: Finding[] }>(
        `/procurement/invoices/${invoice.id}/findings`,
      );
      setFindings((current) => ({ ...current, [invoice.id]: response.data.items }));
    } catch (cause) {
      setError(errorText(cause, "Could not load verification findings."));
    } finally {
      setBusy(null);
    }
  };

  useEffect(() => {
    if (!requestedInvoiceId || !invoices) return;
    const invoice = invoices.items.find((item) => item.id === requestedInvoiceId);
    if (!invoice || findings[invoice.id]) return;
    let active = true;
    apiClient
      .get<{ items: Finding[] }>(`/procurement/invoices/${invoice.id}/findings`)
      .then((response) => {
        if (active) setFindings((current) => ({ ...current, [invoice.id]: response.data.items }));
      })
      .catch((cause: unknown) => {
        if (active) setError(errorText(cause, "Could not load verification findings."));
      });
    return () => {
      active = false;
    };
  }, [findings, invoices, requestedInvoiceId]);

  useEffect(() => {
    if (
      !activeExpandedInvoice ||
      !invoices?.items.some((item) => item.id === activeExpandedInvoice)
    )
      return;
    const row = document.getElementById(`purchase-invoice-${activeExpandedInvoice}`);
    row?.scrollIntoView?.({ block: "center" });
    row?.focus({ preventScroll: true });
  }, [activeExpandedInvoice, invoices]);

  const decideFinding = async (
    invoice: Invoice,
    finding: Finding,
    decision: "accepted" | "waived" | "escalated",
  ) => {
    const justification = notes[finding.id]?.trim();
    if (!justification) {
      setError("Add a short review note before recording this decision.");
      return;
    }
    setBusy(finding.id);
    setError(null);
    try {
      await apiClient.post(`/procurement/findings/${finding.id}/decisions`, {
        decision,
        justification,
      });
      setFindings((current) => ({
        ...current,
        [invoice.id]: (current[invoice.id] ?? []).map((item) =>
          item.id === finding.id && decision !== "escalated"
            ? {
                ...item,
                resolved_at: new Date().toISOString(),
                resolution_type: decision,
                resolution_note: justification,
              }
            : item,
        ),
      }));
      if (decision === "escalated") await load();
    } catch (cause) {
      setError(errorText(cause, "Could not save the verification decision."));
    } finally {
      setBusy(null);
    }
  };

  if (loading) return <LoadingState label="Loading PurchaseVerify" />;
  if (error && !orders && !invoices)
    return (
      <ErrorState
        title="PurchaseVerify unavailable"
        description={error}
        onRetry={() => void load()}
      />
    );
  return (
    <PageFrame
      breadcrumb={[
        { label: "Workspace", to: `/t/${orgSlug}/dashboard` },
        { label: "PurchaseVerify" },
      ]}
      title="PurchaseVerify"
      description="Manage purchase orders and review invoice verification findings before approval."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,2fr)_minmax(300px,1fr)]">
        <section className={`${cardClass} min-w-0`}>
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-lg font-semibold">Purchase orders</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                {orders?.total ?? 0} records
              </p>
            </div>
          </div>
          {orders?.items.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-4">PO number</th>
                    <th className="py-2 pr-4">Supplier</th>
                    <th className="py-2 pr-4">Amount</th>
                    <th className="py-2 pr-4">Delivery</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {orders.items.map((order) => (
                    <tr
                      key={order.id}
                      id={`purchase-order-${order.id}`}
                      tabIndex={-1}
                      aria-current={requestedPurchaseOrderId === order.id ? "true" : undefined}
                      className={
                        requestedPurchaseOrderId === order.id
                          ? "bg-[var(--color-surface-subtle)]"
                          : undefined
                      }
                    >
                      <td className="py-3 pr-4 font-medium">{order.po_number}</td>
                      <td className="py-3 pr-4">{order.supplier_name}</td>
                      <td className="py-3 pr-4 tabular-nums">
                        {order.currency}{" "}
                        {Number(order.total_amount).toLocaleString(undefined, {
                          minimumFractionDigits: 2,
                        })}
                      </td>
                      <td className="py-3 pr-4">
                        {order.delivery_date
                          ? new Date(order.delivery_date).toLocaleDateString()
                          : "—"}
                      </td>
                      <td className="py-3 pr-4 capitalize">{order.status.replaceAll("_", " ")}</td>
                      <td className="py-3">
                        {order.status === "draft" && (
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() => void submitOrder(order)}
                            disabled={busy === order.id || capabilitiesLoading || !canManage}
                          >
                            {busy === order.id ? "Submitting…" : "Submit"}
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
              No purchase orders yet. Add one to begin procurement tracking.
            </p>
          )}
        </section>
        <form onSubmit={createOrder} className={`${cardClass} h-fit space-y-3`}>
          <div>
            <h2 className="text-lg font-semibold">Create purchase order</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Add an order and its first line item.
            </p>
          </div>
          <label className="block text-sm">
            PO number
            <input
              required
              maxLength={64}
              value={form.po_number}
              onChange={(event) => setForm({ ...form, po_number: event.target.value })}
              className={fieldClass}
            />
          </label>
          <label className="block text-sm">
            Supplier
            <select
              required
              value={form.supplier_id}
              onChange={(event) => setForm({ ...form, supplier_id: event.target.value })}
              className={fieldClass}
            >
              <option value="">Choose supplier</option>
              {suppliers.map((supplier) => (
                <option key={supplier.id} value={supplier.id}>
                  {supplier.legal_name}
                </option>
              ))}
            </select>
          </label>
          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm">
              Currency
              <input
                required
                maxLength={3}
                value={form.currency}
                onChange={(event) =>
                  setForm({ ...form, currency: event.target.value.toUpperCase() })
                }
                className={`${fieldClass} uppercase`}
              />
            </label>
            <label className="block text-sm">
              Delivery date
              <input
                type="date"
                value={form.delivery_date}
                onChange={(event) => setForm({ ...form, delivery_date: event.target.value })}
                className={fieldClass}
              />
            </label>
          </div>
          <label className="block text-sm">
            First line item
            <input
              required
              maxLength={512}
              value={form.description}
              onChange={(event) => setForm({ ...form, description: event.target.value })}
              className={fieldClass}
            />
          </label>
          <div className="grid grid-cols-3 gap-3">
            <label className="block text-sm">
              Quantity
              <input
                required
                type="number"
                min="0.000001"
                step="any"
                value={form.quantity}
                onChange={(event) => setForm({ ...form, quantity: event.target.value })}
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Unit price
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={form.unit_price}
                onChange={(event) => setForm({ ...form, unit_price: event.target.value })}
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Tax %
              <input
                required
                type="number"
                min="0"
                max="100"
                step="0.01"
                value={form.tax_rate}
                onChange={(event) => setForm({ ...form, tax_rate: event.target.value })}
                className={fieldClass}
              />
            </label>
          </div>
          <Button
            type="submit"
            disabled={
              busy === "create" || capabilitiesLoading || !canManage || suppliers.length === 0
            }
          >
            {busy === "create" ? "Creating…" : "Create draft PO"}
          </Button>
          {suppliers.length === 0 && (
            <p className="text-xs text-[var(--color-text-secondary)]">
              Add a supplier in{" "}
              <Link className="underline" to={`/t/${orgSlug}/entities`}>
                EntityLink
              </Link>{" "}
              first.
            </p>
          )}
        </form>
      </div>
      {invoiceDocuments.length > 0 && (
        <form onSubmit={registerInvoice} className={`${cardClass} mt-5 space-y-4`}>
          <div>
            <h2 className="text-lg font-semibold">Register supplier invoice</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Record invoice header values from a clean DocumentHub supplier invoice. Total must
              equal subtotal plus tax minus discount.
            </p>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <label className="block text-sm">
              Source document
              <select
                required
                value={invoiceForm.document_id}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, document_id: event.target.value })
                }
                className={fieldClass}
              >
                <option value="">Choose clean invoice</option>
                {invoiceDocuments.map((document) => (
                  <option key={document.id} value={document.id}>
                    {document.filename}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Supplier
              <select
                required
                value={invoiceForm.supplier_id}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, supplier_id: event.target.value })
                }
                className={fieldClass}
              >
                <option value="">Choose supplier</option>
                {suppliers.map((supplier) => (
                  <option key={supplier.id} value={supplier.id}>
                    {supplier.legal_name}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Invoice number
              <input
                required
                maxLength={64}
                value={invoiceForm.invoice_number}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, invoice_number: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Invoice date
              <input
                required
                type="date"
                value={invoiceForm.invoice_date}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, invoice_date: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Due date
              <input
                type="date"
                value={invoiceForm.due_date}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, due_date: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Currency
              <input
                required
                maxLength={3}
                value={invoiceForm.currency}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, currency: event.target.value.toUpperCase() })
                }
                className={`${fieldClass} uppercase`}
              />
            </label>
            <label className="block text-sm">
              Subtotal
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={invoiceForm.subtotal}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, subtotal: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Tax
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={invoiceForm.tax_amount}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, tax_amount: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Discount
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={invoiceForm.discount_amount}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, discount_amount: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              Total
              <input
                required
                type="number"
                min="0"
                step="0.0001"
                value={invoiceForm.total_amount}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, total_amount: event.target.value })
                }
                className={fieldClass}
              />
            </label>
            <label className="block text-sm">
              PO reference
              <input
                maxLength={64}
                value={invoiceForm.po_reference}
                onChange={(event) =>
                  setInvoiceForm({ ...invoiceForm, po_reference: event.target.value })
                }
                className={fieldClass}
              />
            </label>
          </div>
          <Button
            type="submit"
            disabled={
              busy === "invoice-create" || capabilitiesLoading || !canManage || !suppliers.length
            }
          >
            {busy === "invoice-create" ? "Registering…" : "Register for verification"}
          </Button>
        </form>
      )}
      <section className={`${cardClass} mt-5`}>
        <div className="mb-4">
          <h2 className="text-lg font-semibold">Invoice verification</h2>
          <p className="text-sm text-[var(--color-text-secondary)]">
            Review extracted invoices and resolve verification findings.
          </p>
        </div>
        {invoices?.items.length ? (
          <div className="space-y-3">
            {invoices.items.map((invoice) => (
              <article
                key={invoice.id}
                id={`purchase-invoice-${invoice.id}`}
                tabIndex={-1}
                aria-current={activeExpandedInvoice === invoice.id ? "true" : undefined}
                className={`rounded border border-[var(--color-border)] p-4 ${
                  activeExpandedInvoice === invoice.id ? "bg-[var(--color-surface-subtle)]" : ""
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h3 className="font-semibold">
                      {invoice.invoice_number}{" "}
                      <span className="font-normal text-[var(--color-text-secondary)]">
                        · {invoice.supplier_name}
                      </span>
                    </h3>
                    <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                      {new Date(invoice.invoice_date).toLocaleDateString()} · {invoice.currency}{" "}
                      {Number(invoice.total_amount).toLocaleString(undefined, {
                        minimumFractionDigits: 2,
                      })}{" "}
                      ·{" "}
                      <span className="capitalize">
                        {(invoice.verification_status ?? invoice.status).replaceAll("_", " ")}
                      </span>
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Link to={`/t/${orgSlug}/documents/${invoice.document_id}`}>
                      <Button size="sm" variant="outline">
                        Source document
                      </Button>
                    </Link>
                    <Button
                      size="sm"
                      variant="outline"
                      onClick={() => void toggleFindings(invoice)}
                    >
                      {activeExpandedInvoice === invoice.id ? "Hide findings" : "Review findings"}
                    </Button>
                  </div>
                </div>
                {activeExpandedInvoice === invoice.id && (
                  <div className="mt-4 space-y-3">
                    {(busy === invoice.id || requestedInvoiceId === invoice.id) &&
                    !findings[invoice.id] ? (
                      <p className="text-sm">Loading findings…</p>
                    ) : findings[invoice.id]?.length ? (
                      findings[invoice.id].map((finding) => (
                        <div
                          key={finding.id}
                          className="rounded bg-[var(--color-surface-subtle)] p-4"
                        >
                          <div className="flex flex-wrap justify-between gap-2">
                            <h4 className="font-medium">{finding.title}</h4>
                            <span className="text-xs uppercase">
                              {finding.severity} · {finding.finding_type.replaceAll("_", " ")}
                            </span>
                          </div>
                          <p className="mt-1 text-sm">{finding.description}</p>
                          {(finding.expected_value || finding.actual_value) && (
                            <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                              Expected: {finding.expected_value ?? "—"} · Actual:{" "}
                              {finding.actual_value ?? "—"}
                            </p>
                          )}
                          {finding.resolved_at ? (
                            <p className="mt-3 text-sm">
                              Resolved: {finding.resolution_type} — {finding.resolution_note}
                            </p>
                          ) : (
                            <div className="mt-3 space-y-2">
                              <label className="block text-sm">
                                Review note
                                <textarea
                                  required
                                  value={notes[finding.id] ?? ""}
                                  onChange={(event) =>
                                    setNotes((current) => ({
                                      ...current,
                                      [finding.id]: event.target.value,
                                    }))
                                  }
                                  className={fieldClass}
                                  rows={2}
                                />
                              </label>
                              <div className="flex flex-wrap gap-2">
                                <Button
                                  size="sm"
                                  onClick={() => void decideFinding(invoice, finding, "accepted")}
                                  disabled={busy === finding.id || !canManage}
                                >
                                  Accept finding
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => void decideFinding(invoice, finding, "waived")}
                                  disabled={busy === finding.id || !canManage}
                                >
                                  Waive
                                </Button>
                                <Button
                                  size="sm"
                                  variant="outline"
                                  onClick={() => void decideFinding(invoice, finding, "escalated")}
                                  disabled={busy === finding.id || !canManage}
                                >
                                  Escalate
                                </Button>
                              </div>
                            </div>
                          )}
                        </div>
                      ))
                    ) : (
                      <p className="rounded bg-[var(--color-surface-subtle)] p-4 text-sm text-[var(--color-text-secondary)]">
                        No verification findings are recorded for this invoice yet.
                      </p>
                    )}
                  </div>
                )}
              </article>
            ))}
          </div>
        ) : (
          <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
            No purchase invoices are available yet. Upload an invoice in{" "}
            <Link className="underline" to={`/t/${orgSlug}/documents`}>
              DocumentHub
            </Link>{" "}
            and process it through TruthOCR before verification.
          </p>
        )}
      </section>
    </PageFrame>
  );
}
