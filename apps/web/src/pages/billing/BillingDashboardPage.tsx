import { useCallback, useEffect, useState } from "react";
import { ArrowRight, CreditCard, FileClock, Gauge, Users } from "lucide-react";
import { Link } from "react-router";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";

type Subscription = { id: string; plan_id: string; status: string; current_period_end: string };
type Plan = { id: string; name: string };
type InvoiceList = {
  invoices: Array<{ id: string; status: string; amount_due: string; currency: string }>;
  total: number;
};
type Summary = {
  by_metric: Record<string, { total_quantity?: string | number }>;
  total_events: number;
  total_billable: string | number;
};
const links = [
  {
    to: "subscription",
    label: "Subscription",
    description: "Review your current plan and renewal.",
    Icon: Users,
  },
  {
    to: "history",
    label: "Billing history",
    description: "Browse invoices, payments, and saved methods.",
    Icon: FileClock,
  },
  {
    to: "usage",
    label: "Usage",
    description: "Review metered activity for this month.",
    Icon: Gauge,
  },
  {
    to: "pricing",
    label: "Plans and pricing",
    description: "Review current catalog plans and prices.",
    Icon: CreditCard,
  },
];

const BillingDashboardPage = () => {
  const { activeOrganization } = useOrganization();
  const [subscription, setSubscription] = useState<Subscription | null>(null);
  const [planName, setPlanName] = useState("");
  const [invoiceData, setInvoiceData] = useState<InvoiceList | null>(null);
  const [usage, setUsage] = useState<Summary | null>(null);
  const [errors, setErrors] = useState<string[]>([]);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => {
    const now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), 1);
    const date = (value: Date) =>
      `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
    const results = await Promise.allSettled([
      apiClient.get<Subscription[]>("/billing/subscriptions"),
      apiClient.get<InvoiceList>("/billing/invoices", { params: { limit: 10, offset: 0 } }),
      apiClient.get<Summary>("/billing/usage/summary", {
        params: { period_start: date(start), period_end: date(now) },
      }),
      apiClient.get<Plan[]>("/billing/plans", { params: { status: "active", is_public: true } }),
    ]);
    const messages: string[] = [];
    if (results[0].status === "fulfilled") {
      const current = results[0].value.data.find((item) =>
        ["active", "trialing", "past_due", "pending_cancellation"].includes(item.status),
      );
      setSubscription(current ?? results[0].value.data[0] ?? null);
      if (current) {
        try {
          const detail = await apiClient.get<{ name?: string }>(
            `/billing/plans/${current.plan_id}`,
          );
          setPlanName(detail.data.name ?? "Current plan");
        } catch {
          setPlanName("Current plan");
        }
      } else setPlanName("");
    } else messages.push("Subscription summary is unavailable.");
    if (results[1].status === "fulfilled") setInvoiceData(results[1].value.data);
    else messages.push("Invoice summary is unavailable.");
    if (results[2].status === "fulfilled") setUsage(results[2].value.data);
    else messages.push("Usage summary is unavailable.");
    if (results[3].status === "rejected") messages.push("Plan catalog is unavailable.");
    setErrors(messages);
    setLoading(false);
  }, []);
  useEffect(() => {
    let cancelled = false;
    const task = window.setTimeout(() => {
      if (!cancelled) void load();
    }, 0);
    return () => {
      cancelled = true;
      window.clearTimeout(task);
    };
  }, [load]);
  const due = invoiceData?.invoices.filter((invoice) => Number(invoice.amount_due) > 0) ?? [];
  const currency = due[0]?.currency ?? activeOrganization?.default_currency ?? "USD";
  const dueTotal = due.reduce((sum, invoice) => sum + Number(invoice.amount_due || 0), 0);
  return (
    <main className="mx-auto max-w-7xl space-y-8 p-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Account</p>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">Billing overview</h1>
        <p className="mt-2 text-gray-600">
          Live subscription, invoice, and usage information for{" "}
          {activeOrganization?.name ?? "this workspace"}.
        </p>
      </header>
      {errors.length > 0 && (
        <div
          role="status"
          className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900"
        >
          <p className="font-semibold">Some billing data could not be loaded.</p>
          <ul className="mt-2 list-inside list-disc">
            {errors.map((message) => (
              <li key={message}>{message}</li>
            ))}
          </ul>
        </div>
      )}
      {loading ? (
        <p role="status" className="rounded-xl border bg-white p-6 text-gray-600">
          Loading billing summary…
        </p>
      ) : (
        <section className="grid gap-4 md:grid-cols-3" aria-label="Billing summary">
          <article className="rounded-xl border bg-white p-5">
            <p className="text-sm text-gray-500">Subscription</p>
            <p className="mt-2 text-xl font-semibold text-gray-900">
              {subscription ? planName || "Current plan" : "No subscription"}
            </p>
            <p className="mt-1 text-sm capitalize text-gray-600">
              {subscription
                ? `${subscription.status.replaceAll("_", " ")} · renews ${new Date(subscription.current_period_end).toLocaleDateString()}`
                : "Select a plan to get started."}
            </p>
          </article>
          <article className="rounded-xl border bg-white p-5">
            <p className="text-sm text-gray-500">Outstanding invoices</p>
            <p className="mt-2 text-xl font-semibold text-gray-900">{due.length}</p>
            <p className="mt-1 text-sm text-gray-600">
              {new Intl.NumberFormat(undefined, { style: "currency", currency }).format(dueTotal)}{" "}
              due
            </p>
          </article>
          <article className="rounded-xl border bg-white p-5">
            <p className="text-sm text-gray-500">Usage events this month</p>
            <p className="mt-2 text-xl font-semibold text-gray-900">
              {Number(usage?.total_events ?? 0).toLocaleString()}
            </p>
            <p className="mt-1 text-sm text-gray-600">
              {Object.keys(usage?.by_metric ?? {}).length} metered categories
            </p>
          </article>
        </section>
      )}
      <section className="grid gap-5 md:grid-cols-2 xl:grid-cols-4" aria-label="Billing sections">
        {links.map(({ to, label, description, Icon }) => (
          <article key={to} className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm">
            <Icon className="h-7 w-7 text-blue-700" aria-hidden="true" />
            <h2 className="mt-4 text-lg font-semibold text-gray-900">{label}</h2>
            <p className="mt-2 text-sm text-gray-600">{description}</p>
            <Link
              className="mt-5 inline-flex items-center gap-2 font-medium text-blue-700 hover:text-blue-900"
              to={to}
            >
              Open {label.toLowerCase()}
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Link>
          </article>
        ))}
      </section>
    </main>
  );
};

export default BillingDashboardPage;
