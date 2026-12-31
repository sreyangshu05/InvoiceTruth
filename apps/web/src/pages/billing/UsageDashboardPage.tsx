import { useEffect, useState } from "react";
import { Activity, BarChart3, Database, RefreshCw } from "lucide-react";
import { apiClient } from "@/lib/api";

type Metric = {
  total_quantity?: number | string;
  billable_quantity?: number | string;
  overage_quantity?: number | string;
  total_amount?: number | string;
};
type UsageSummary = {
  period_start: string;
  period_end: string;
  by_metric: Record<string, Metric>;
  total_events: number;
  total_billable: number | string;
};
const metricCards = [
  { key: "documents", title: "Processed documents", Icon: Activity },
  { key: "ocr_pages", title: "OCR pages", Icon: BarChart3 },
  { key: "storage_bytes", title: "Storage", Icon: Database },
];
const datePart = (date: Date) =>
  `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;

export default function UsageDashboardPage() {
  const [summary, setSummary] = useState<UsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  async function load() {
    setLoading(true);
    setError("");
    const now = new Date();
    const start = new Date(now.getFullYear(), now.getMonth(), 1);
    try {
      const response = await apiClient.get<UsageSummary>("/billing/usage/summary", {
        params: { period_start: datePart(start), period_end: datePart(now) },
      });
      setSummary(response.data);
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(
        detail || "Usage could not be loaded. Check billing usage permissions and try again.",
      );
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void load();
  }, []);
  return (
    <main className="mx-auto max-w-7xl space-y-6 p-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">Billing</p>
          <h1 className="mt-2 text-3xl font-bold text-gray-900">Usage and limits</h1>
          <p className="mt-2 text-gray-600">
            Metered activity for the current month, reported by the billing service.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void load()}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm font-medium text-gray-700 disabled:opacity-50"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </header>
      {error && (
        <p
          role="alert"
          className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800"
        >
          {error}
        </p>
      )}
      {loading ? (
        <p role="status" className="rounded-xl border bg-white p-6 text-gray-600">
          Loading usage…
        </p>
      ) : (
        summary && (
          <>
            <p className="text-sm text-gray-600">
              Period: {summary.period_start} to {summary.period_end}
            </p>
            <section className="grid gap-4 md:grid-cols-3" aria-label="Usage categories">
              {metricCards.map(({ key, title, Icon }) => {
                const metric =
                  summary.by_metric[key] ?? summary.by_metric[key.replaceAll("_", ".")] ?? null;
                return (
                  <article key={key} className="rounded-xl border border-gray-200 bg-white p-5">
                    <Icon className="h-6 w-6 text-blue-700" aria-hidden="true" />
                    <h2 className="mt-4 font-semibold text-gray-900">{title}</h2>
                    <p className="mt-2 text-2xl font-bold text-gray-900">
                      {metric ? Number(metric.total_quantity ?? 0).toLocaleString() : "0"}
                    </p>
                    <p className="mt-1 text-sm text-gray-600">
                      Billable:{" "}
                      {metric ? Number(metric.billable_quantity ?? 0).toLocaleString() : "0"}
                    </p>
                    {metric && Number(metric.overage_quantity ?? 0) > 0 && (
                      <p className="mt-1 text-sm text-amber-700">
                        Over limit: {Number(metric.overage_quantity).toLocaleString()}
                      </p>
                    )}
                  </article>
                );
              })}
            </section>
            <section className="rounded-xl border border-gray-200 bg-white p-5">
              <h2 className="font-semibold text-gray-900">All metered activity</h2>
              {Object.keys(summary.by_metric).length ? (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase text-gray-500">
                      <tr>
                        <th className="py-2">Metric</th>
                        <th className="py-2">Quantity</th>
                        <th className="py-2">Billable</th>
                        <th className="py-2">Amount</th>
                      </tr>
                    </thead>
                    <tbody>
                      {Object.entries(summary.by_metric).map(([name, metric]) => (
                        <tr key={name} className="border-t">
                          <td className="py-3 font-medium text-gray-900">
                            {name.replaceAll("_", " ")}
                          </td>
                          <td className="py-3">
                            {Number(metric.total_quantity ?? 0).toLocaleString()}
                          </td>
                          <td className="py-3">
                            {Number(metric.billable_quantity ?? 0).toLocaleString()}
                          </td>
                          <td className="py-3">
                            {Number(metric.total_amount ?? 0).toLocaleString()}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="mt-2 text-sm text-gray-600">
                  The service returned no usage aggregates for this period.
                </p>
              )}
            </section>
          </>
        )
      )}
    </main>
  );
}
