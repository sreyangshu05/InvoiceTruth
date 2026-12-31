import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router";
import { apiClient } from "@/lib/api";

type Subscription = {
  id: string;
  plan_id: string;
  price_id: string;
  status: string;
  current_period_start: string;
  current_period_end: string;
  quantity: number;
  cancel_at_period_end: boolean;
  trial_end: string | null;
};
type Plan = {
  id: string;
  name: string;
  description: string | null;
  interval: string;
  features: Record<string, unknown>;
  limits: Record<string, unknown>;
};

export default function SubscriptionManagementPage() {
  const [subscriptions, setSubscriptions] = useState<Subscription[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [subscriptionResponse, planResponse] = await Promise.all([
        apiClient.get<Subscription[]>("/billing/subscriptions"),
        apiClient.get<Plan[]>("/billing/plans", { params: { status: "active", is_public: true } }),
      ]);
      setSubscriptions(subscriptionResponse.data);
      setPlans(planResponse.data);
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(
        detail ||
          "Subscription details could not be loaded. Check billing permissions and try again.",
      );
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);

  async function updateSubscription(subscription: Subscription, action: "cancel" | "reactivate") {
    if (
      action === "cancel" &&
      !window.confirm("Cancel this subscription at the end of its current billing period?")
    )
      return;
    setBusy(subscription.id);
    setError("");
    setNotice("");
    try {
      const response = await apiClient.post<Subscription>(
        `/billing/subscriptions/${subscription.id}/${action}`,
        action === "cancel"
          ? { immediate: false, reason: "Cancelled by organization administrator" }
          : {},
      );
      setSubscriptions((items) =>
        items.map((item) => (item.id === subscription.id ? response.data : item)),
      );
      setNotice(action === "cancel" ? "Cancellation scheduled." : "Subscription reactivated.");
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(detail || "The subscription could not be updated.");
    } finally {
      setBusy("");
    }
  }

  const planById = new Map(plans.map((plan) => [plan.id, plan]));
  return (
    <main className="mx-auto max-w-5xl space-y-6 p-6">
      <header>
        <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Billing</p>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">Subscription</h1>
        <p className="mt-2 text-gray-600">
          Current plans, billing periods, and lifecycle controls for this workspace.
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
      {loading ? (
        <p role="status" className="rounded-xl border bg-white p-6 text-gray-600">
          Loading subscriptions…
        </p>
      ) : subscriptions.length ? (
        <div className="space-y-4">
          {subscriptions.map((subscription) => {
            const plan = planById.get(subscription.plan_id);
            return (
              <article
                key={subscription.id}
                className="rounded-xl border border-gray-200 bg-white p-6 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-4">
                  <div>
                    <h2 className="text-xl font-semibold text-gray-900">{plan?.name ?? "Plan"}</h2>
                    <p className="mt-1 text-sm text-gray-600">
                      {plan?.description ?? `Plan ID ${subscription.plan_id}`}
                    </p>
                  </div>
                  <span className="rounded-full bg-blue-50 px-3 py-1 text-sm font-medium capitalize text-blue-800">
                    {subscription.status.replaceAll("_", " ")}
                  </span>
                </div>
                <dl className="mt-5 grid gap-4 sm:grid-cols-3">
                  <div>
                    <dt className="text-xs uppercase text-gray-500">Billing period</dt>
                    <dd className="mt-1 text-sm text-gray-900">
                      {new Date(subscription.current_period_start).toLocaleDateString()} –{" "}
                      {new Date(subscription.current_period_end).toLocaleDateString()}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-gray-500">Quantity</dt>
                    <dd className="mt-1 text-sm text-gray-900">{subscription.quantity}</dd>
                  </div>
                  <div>
                    <dt className="text-xs uppercase text-gray-500">Renewal</dt>
                    <dd className="mt-1 text-sm text-gray-900">
                      {subscription.cancel_at_period_end
                        ? "Cancellation scheduled"
                        : "Renews automatically"}
                    </dd>
                  </div>
                </dl>
                <div className="mt-5 flex flex-wrap gap-3">
                  {subscription.cancel_at_period_end || subscription.status === "cancelled" ? (
                    <button
                      type="button"
                      disabled={busy === subscription.id}
                      onClick={() => void updateSubscription(subscription, "reactivate")}
                      className="rounded-lg bg-blue-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                    >
                      {busy === subscription.id ? "Saving…" : "Reactivate"}
                    </button>
                  ) : (
                    <button
                      type="button"
                      disabled={busy === subscription.id}
                      onClick={() => void updateSubscription(subscription, "cancel")}
                      className="rounded-lg border border-red-300 px-4 py-2 text-sm font-semibold text-red-700 disabled:opacity-50"
                    >
                      {busy === subscription.id ? "Saving…" : "Cancel at period end"}
                    </button>
                  )}
                  <Link
                    className="rounded-lg border border-gray-300 px-4 py-2 text-sm font-semibold text-gray-700"
                    to="../history"
                  >
                    Billing history
                  </Link>
                </div>
              </article>
            );
          })}
        </div>
      ) : (
        <section className="rounded-xl border border-gray-200 bg-white p-6">
          <h2 className="font-semibold text-gray-900">No subscription for this workspace</h2>
          <p className="mt-2 text-sm text-gray-600">
            The subscription API returned no active or historical subscription records.
          </p>
          <Link className="mt-4 inline-block font-medium text-blue-700 underline" to="../pricing">
            Browse available plans
          </Link>
        </section>
      )}
    </main>
  );
}
