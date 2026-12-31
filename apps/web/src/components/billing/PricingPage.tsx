import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router";
import { Check, RefreshCw } from "lucide-react";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";

type Plan = {
  id: string;
  name: string;
  description: string | null;
  interval: string;
  interval_count: number;
  trial_days: number;
  features: Record<string, unknown>;
  limits: Record<string, unknown>;
  sort_order: number;
};
type Price = {
  id: string;
  plan_id: string;
  currency: string;
  amount: string;
  billing_interval: string;
  interval_count: number;
  status: string;
  type: string;
};
const formatAmount = (price: Price) => {
  const amount = Number(price.amount);
  return Number.isFinite(amount)
    ? new Intl.NumberFormat(undefined, { style: "currency", currency: price.currency }).format(
        amount,
      )
    : `${price.amount} ${price.currency}`;
};
const formatInterval = (price: Price) =>
  `/${price.interval_count > 1 ? `${price.interval_count} ` : ""}${price.billing_interval}${price.interval_count > 1 ? "s" : ""}`;

export const PricingPage = () => {
  const { activeOrganization } = useOrganization();
  const navigate = useNavigate();
  const [plans, setPlans] = useState<Plan[]>([]);
  const [prices, setPrices] = useState<Price[]>([]);
  const [cycle, setCycle] = useState("month");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [planResponse, priceResponse] = await Promise.all([
        apiClient.get<Plan[]>("/billing/plans", {
          params: { status: "active", is_public: true, limit: 200 },
        }),
        apiClient.get<Price[]>("/billing/prices", { params: { status: "active", limit: 200 } }),
      ]);
      setPlans(
        planResponse.data.sort(
          (a, b) => a.sort_order - b.sort_order || a.name.localeCompare(b.name),
        ),
      );
      setPrices(priceResponse.data);
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(
        detail ||
          "The current plan catalog could not be loaded. Check billing catalog permissions and try again.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  const availableCycles = useMemo(
    () => [...new Set(prices.map((price) => price.billing_interval))].sort(),
    [prices],
  );
  useEffect(() => {
    if (availableCycles.length && !availableCycles.includes(cycle))
      setCycle(availableCycles.includes("month") ? "month" : availableCycles[0]);
  }, [availableCycles, cycle]);
  const planPrices = (plan: Plan) =>
    prices
      .filter((price) => price.plan_id === plan.id && price.billing_interval === cycle)
      .sort((a, b) => Number(a.amount) - Number(b.amount));

  async function startSubscription(plan: Plan, price: Price) {
    if (!activeOrganization) return;
    setBusy(plan.id);
    setError("");
    setNotice("");
    try {
      await apiClient.post("/billing/subscriptions", {
        billing_account_id: activeOrganization.id,
        plan_id: plan.id,
        price_id: price.id,
        quantity: 1,
        trial_days: plan.trial_days || undefined,
      });
      navigate("../subscription");
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(
        detail ||
          "The subscription was not created. The billing service may require an active payment provider or a billing permission.",
      );
    } finally {
      setBusy("");
    }
  }

  return (
    <main className="mx-auto max-w-7xl space-y-8 p-6">
      <header className="text-center">
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Billing</p>
        <h1 className="mt-2 text-4xl font-bold text-gray-900">Plans and pricing</h1>
        <p className="mx-auto mt-3 max-w-2xl text-gray-600">
          Plan details and prices are loaded from the active billing catalog for this workspace.
        </p>
      </header>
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
      {!loading && availableCycles.length > 1 && (
        <div className="flex justify-center gap-2" aria-label="Billing interval">
          {availableCycles.map((interval) => (
            <button
              key={interval}
              type="button"
              onClick={() => setCycle(interval)}
              aria-pressed={cycle === interval}
              className={`rounded-lg px-4 py-2 text-sm font-medium capitalize ${cycle === interval ? "bg-blue-700 text-white" : "border border-gray-300 bg-white text-gray-700"}`}
            >
              {interval}
            </button>
          ))}
        </div>
      )}
      {loading ? (
        <p role="status" className="rounded-xl border bg-white p-8 text-center text-gray-600">
          Loading current plans…
        </p>
      ) : plans.length ? (
        <section className="grid gap-5 md:grid-cols-2 xl:grid-cols-3" aria-label="Available plans">
          {plans.map((plan) => {
            const matchingPrices = planPrices(plan);
            return (
              <article
                key={plan.id}
                className="flex flex-col rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
              >
                <div>
                  <h2 className="text-xl font-bold text-gray-900">{plan.name}</h2>
                  <p className="mt-2 min-h-10 text-sm text-gray-600">
                    {plan.description || "Plan provided by the billing catalog."}
                  </p>
                </div>
                {matchingPrices.length ? (
                  <div className="mt-5 space-y-3">
                    {matchingPrices.map((price) => (
                      <div key={price.id} className="rounded-lg bg-gray-50 p-4">
                        <p className="text-2xl font-bold text-gray-900">
                          {formatAmount(price)}
                          <span className="ml-1 text-sm font-normal text-gray-500">
                            {formatInterval(price)}
                          </span>
                        </p>
                        <p className="mt-1 text-xs capitalize text-gray-500">
                          {price.type.replaceAll("_", " ")} · {price.currency}
                        </p>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="mt-5 rounded-lg bg-amber-50 p-3 text-sm text-amber-800">
                    No active {cycle} price is configured for this plan.
                  </p>
                )}
                <div className="mt-5">
                  <h3 className="text-sm font-semibold text-gray-800">Included features</h3>
                  {Object.keys(plan.features).length ? (
                    <ul className="mt-2 space-y-2">
                      {Object.entries(plan.features).map(([key, value]) => (
                        <li key={key} className="flex gap-2 text-sm text-gray-700">
                          <Check className="h-4 w-4 shrink-0 text-green-600" />
                          <span>
                            <span className="capitalize">{key.replaceAll("_", " ")}</span>:{" "}
                            {typeof value === "string" ? value : String(value)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="mt-2 text-sm text-gray-500">No feature details configured.</p>
                  )}
                </div>
                <div className="mt-4">
                  <h3 className="text-sm font-semibold text-gray-800">Limits</h3>
                  {Object.keys(plan.limits).length ? (
                    <dl className="mt-2 grid grid-cols-2 gap-2">
                      {Object.entries(plan.limits).map(([key, value]) => (
                        <div key={key} className="rounded bg-gray-50 px-3 py-2">
                          <dt className="text-xs capitalize text-gray-500">
                            {key.replaceAll("_", " ")}
                          </dt>
                          <dd className="text-sm font-medium text-gray-900">
                            {typeof value === "string" ? value : String(value)}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  ) : (
                    <p className="mt-2 text-sm text-gray-500">No limits configured.</p>
                  )}
                </div>
                <div className="mt-auto pt-6">
                  {matchingPrices.map((price) => (
                    <button
                      key={price.id}
                      type="button"
                      disabled={busy === plan.id}
                      onClick={() => void startSubscription(plan, price)}
                      className="mb-2 w-full rounded-lg bg-blue-700 px-4 py-3 text-sm font-semibold text-white hover:bg-blue-800 disabled:cursor-wait disabled:opacity-50"
                    >
                      {busy === plan.id ? "Starting subscription…" : `Choose ${plan.name}`}
                    </button>
                  ))}
                </div>
              </article>
            );
          })}
        </section>
      ) : (
        <section className="rounded-xl border border-dashed border-gray-300 bg-white p-10 text-center">
          <h2 className="text-lg font-semibold text-gray-900">No public plans available</h2>
          <p className="mt-2 text-sm text-gray-600">
            The billing catalog returned no active public plans. An administrator can publish plans
            and prices in AdminControl.
          </p>
          <button
            type="button"
            onClick={() => void load()}
            className="mt-4 inline-flex items-center gap-2 rounded-lg border px-4 py-2 text-sm font-medium"
          >
            <RefreshCw className="h-4 w-4" />
            Reload catalog
          </button>
        </section>
      )}
      <p className="text-center text-sm text-gray-500">
        Subscription changes are applied by the billing service.{" "}
        <Link to="../subscription" className="font-medium text-blue-700 underline">
          View current subscription
        </Link>
      </p>
    </main>
  );
};

export default PricingPage;
