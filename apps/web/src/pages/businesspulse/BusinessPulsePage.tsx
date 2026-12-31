import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";

type JsonRecord = Record<string, unknown>;
type Report = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  report_type: string;
  data_sources: string[];
  dimensions: string[];
  metrics: Array<Record<string, unknown>>;
  is_template: boolean;
  created_at: string;
};
type ReportList = { reports: Report[]; total: number };
type ReportExecution = {
  execution_id: string;
  status: string;
  row_count: number;
  execution_duration_ms: number;
  data: JsonRecord | null;
  export: JsonRecord | null;
  as_of: string;
};
type Tab = "overview" | "financial" | "procurement" | "delivery" | "risk" | "reports" | "insights";

const panel =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const field =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const inputDate = (value: Date) => value.toISOString().slice(0, 10);
const errorText = (error: unknown) => {
  const response = (error as { response?: { data?: { detail?: string; title?: string } } })
    ?.response?.data;
  return (
    response?.detail ??
    response?.title ??
    (error instanceof Error ? error.message : "The request failed.")
  );
};
const humanize = (value: string) => value.replaceAll("_", " ");
const valueText = (value: unknown) => {
  if (value == null) return "—";
  if (typeof value === "string" || typeof value === "number" || typeof value === "boolean")
    return String(value);
  return JSON.stringify(value);
};
function JsonPanel({
  title,
  data,
  empty = "No data is available for this period.",
}: {
  title: string;
  data: unknown;
  empty?: string;
}) {
  if (data == null)
    return (
      <section className={panel}>
        <h2 className="mb-3 text-lg font-semibold">{title}</h2>
        <p className="text-sm text-[var(--color-text-secondary)]">{empty}</p>
      </section>
    );
  if (Array.isArray(data))
    return (
      <section className={`${panel} overflow-x-auto`}>
        <h2 className="mb-3 text-lg font-semibold">{title}</h2>
        {data.length ? (
          <pre className="max-h-[32rem] overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-4 text-xs">
            {JSON.stringify(data, null, 2)}
          </pre>
        ) : (
          <p className="text-sm text-[var(--color-text-secondary)]">{empty}</p>
        )}
      </section>
    );
  if (typeof data !== "object")
    return (
      <section className={panel}>
        <h2 className="mb-3 text-lg font-semibold">{title}</h2>
        <p>{valueText(data)}</p>
      </section>
    );
  const entries = Object.entries(data as JsonRecord);
  const scalar = entries.filter(
    ([, value]) => value == null || ["string", "number", "boolean"].includes(typeof value),
  );
  const nested = entries.filter(([, value]) => value != null && typeof value === "object");
  return (
    <section className={panel}>
      <h2 className="mb-4 text-lg font-semibold">{title}</h2>
      {scalar.length > 0 && (
        <dl className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {scalar.map(([key, value]) => (
            <div key={key} className="rounded border border-[var(--color-border)] p-3">
              <dt className="text-xs capitalize text-[var(--color-text-secondary)]">
                {humanize(key)}
              </dt>
              <dd className="mt-1 break-words text-sm font-semibold">{valueText(value)}</dd>
            </div>
          ))}
        </dl>
      )}
      {nested.map(([key, value]) => (
        <div key={key} className="mt-4">
          <h3 className="mb-2 text-sm font-semibold capitalize">{humanize(key)}</h3>
          <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-3 text-xs">
            {JSON.stringify(value, null, 2)}
          </pre>
        </div>
      ))}
    </section>
  );
}

export function BusinessPulsePage() {
  const { activeOrganization } = useOrganization();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const organizationId = activeOrganization?.id ?? "";
  const root = `/organizations/${organizationId}/businesspulse`;
  const [tab, setTab] = useState<Tab>("overview");
  const [periodStart, setPeriodStart] = useState(() =>
    inputDate(new Date(Date.now() - 89 * 86400000)),
  );
  const [periodEnd, setPeriodEnd] = useState(() => inputDate(new Date()));
  const [currency, setCurrency] = useState("USD");
  const [overview, setOverview] = useState<JsonRecord | null>(null);
  const [domainData, setDomainData] = useState<Record<string, unknown>>({});
  const [reports, setReports] = useState<Report[]>([]);
  const [reportResult, setReportResult] = useState<ReportExecution | JsonRecord | null>(null);
  const [insightResult, setInsightResult] = useState<JsonRecord | null>(null);
  const [queryText, setQueryText] = useState("");
  const [reportForm, setReportForm] = useState({
    code: "",
    name: "",
    description: "",
    report_type: "financial",
    data_sources: '["financial"]',
    dimensions: "[]",
    metrics: '[{"name":"count","aggregation":"count"}]',
  });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const canDashboard = capabilities.has("analytics.dashboard.read");
  const canFinancial =
    capabilities.has("analytics.financial.read") || capabilities.has("analytics.revenue.read");
  const canProcurement =
    capabilities.has("analytics.procurement.read") || capabilities.has("analytics.supplier.read");
  const canDelivery =
    capabilities.has("analytics.delivery.read") || capabilities.has("analytics.service.read");
  const canRisk =
    capabilities.has("analytics.discrepancy.read") ||
    capabilities.has("analytics.exposure.read") ||
    capabilities.has("analytics.risk.read");
  const canReportRead = capabilities.has("analytics.report.read");
  const canReportManage = capabilities.has("analytics.report.manage");
  const canReportExecute = capabilities.has("analytics.report.execute");
  const params = `period_start=${periodStart}&period_end=${periodEnd}&currency=${currency}`;

  const load = useCallback(async () => {
    if (!organizationId) {
      setLoading(false);
      setError("Select an organization to open BusinessPulse.");
      return;
    }
    setLoading(true);
    setError(null);
    setNotice(null);
    const [dashboardResult, reportResult] = await Promise.allSettled([
      canDashboard
        ? apiClient.get<JsonRecord>(`${root}/dashboard?${params}`)
        : Promise.reject(new Error("Dashboard access is not granted.")),
      canReportRead
        ? apiClient.get<ReportList>(`${root}/reports?limit=100&offset=0`)
        : Promise.reject(new Error("Report access is not granted.")),
    ]);
    if (dashboardResult.status === "fulfilled") setOverview(dashboardResult.value.data);
    else setOverview(null);
    if (reportResult.status === "fulfilled") setReports(reportResult.value.data.reports);
    else setReports([]);
    if (dashboardResult.status === "rejected" && reportResult.status === "rejected")
      setError("BusinessPulse is unavailable for the current organization role or API setup.");
    else if (dashboardResult.status === "rejected" || reportResult.status === "rejected")
      setNotice(
        "Some BusinessPulse areas are unavailable for your role; available reports or metrics remain shown.",
      );
    setLoading(false);
  }, [organizationId, canDashboard, canReportRead, params, root]);

  useEffect(() => {
    if (!capabilitiesLoading) void load();
  }, [capabilitiesLoading, load]);

  const loadDomain = useCallback(
    async (section: "financial" | "procurement" | "delivery" | "risk") => {
      const endpoints: Record<typeof section, string> = {
        financial: `${root}/financial/revenue?${params}`,
        procurement: `${root}/procurement/performance?${params}`,
        delivery: `${root}/delivery/performance?${params}`,
        risk: `${root}/discrepancy/analytics?${params}`,
      };
      try {
        const result = await apiClient.get<JsonRecord>(endpoints[section]);
        setDomainData((current) => ({ ...current, [section]: result.data }));
      } catch (cause) {
        setDomainData((current) => ({ ...current, [section]: { error: errorText(cause) } }));
      }
    },
    [root, params],
  );
  useEffect(() => {
    if (["financial", "procurement", "delivery", "risk"].includes(tab))
      void loadDomain(tab as "financial" | "procurement" | "delivery" | "risk");
  }, [tab, loadDomain]);

  async function action(run: () => Promise<unknown>, success: string, refresh = false) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await run();
      setNotice(success);
      if (refresh) await load();
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }
  async function createReport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const dataSources = JSON.parse(reportForm.data_sources) as string[];
      const dimensions = JSON.parse(reportForm.dimensions) as string[];
      const metrics = JSON.parse(reportForm.metrics) as Array<Record<string, unknown>>;
      await apiClient.post(`${root}/reports`, {
        code: reportForm.code,
        name: reportForm.name,
        description: reportForm.description || null,
        report_type: reportForm.report_type,
        data_sources: dataSources,
        dimensions,
        metrics,
        show_totals: true,
        show_subtotals: false,
        page_size: 100,
        max_page_size: 1000,
        is_template: false,
      });
      setNotice("Report definition created.");
      setReportForm({
        code: "",
        name: "",
        description: "",
        report_type: "financial",
        data_sources: '["financial"]',
        dimensions: "[]",
        metrics: '[{"name":"count","aggregation":"count"}]',
      });
      await load();
    } catch (cause) {
      setError(
        cause instanceof SyntaxError
          ? "Report data sources, dimensions, and metrics must be valid JSON."
          : errorText(cause),
      );
    } finally {
      setBusy(false);
    }
  }
  async function executeReport(report: Report) {
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<ReportExecution>(`${root}/reports/${report.id}/execute`, {
        parameters: { period_start: periodStart, period_end: periodEnd, currency },
        output_format: "json",
      });
      setReportResult(result.data);
      setNotice(`Report ${report.name} executed.`);
    } catch (cause) {
      setError(errorText(cause));
    } finally {
      setBusy(false);
    }
  }
  async function askBusinessPulse(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await action(async () => {
      const result = await apiClient.post<JsonRecord>(`${root}/ai/query`, {
        query_text: queryText,
        max_results: 50,
      });
      setInsightResult(result.data);
    }, "BusinessPulse query completed.");
  }
  async function createExecutiveSummary() {
    await action(async () => {
      const result = await apiClient.post<JsonRecord>(`${root}/ai/executive-summary`, {
        period_start: periodStart,
        period_end: periodEnd,
        currency,
      });
      setInsightResult(result.data);
    }, "Executive summary generated.");
  }

  const sections = useMemo(
    () =>
      overview
        ? Object.entries(overview).filter(
            ([key]) =>
              key !== "period" &&
              key !== "currency" &&
              key !== "business_unit" &&
              key !== "navigation",
          )
        : [],
    [overview],
  );
  if (capabilitiesLoading || loading)
    return (
      <PageFrame
        title="BusinessPulse"
        description="Organization-wide reporting and operational analytics."
      >
        <LoadingState />
      </PageFrame>
    );
  if (error && !overview && !reports.length)
    return (
      <PageFrame
        title="BusinessPulse"
        description="Organization-wide reporting and operational analytics."
      >
        <ErrorState
          title="BusinessPulse unavailable"
          description={error}
          onRetry={() => void load()}
        />
      </PageFrame>
    );

  return (
    <PageFrame
      title="BusinessPulse"
      description="Organization-wide reporting and operational analytics."
      actions={
        <Button variant="outline" disabled={busy} onClick={() => void load()}>
          Refresh
        </Button>
      }
    >
      {error && (
        <p
          role="alert"
          className="rounded border border-red-300 bg-red-50 p-3 text-sm text-red-900"
        >
          {error}
        </p>
      )}
      {notice && (
        <p
          role="status"
          className="rounded border border-[var(--color-border)] bg-[var(--color-verified-surface)] p-3 text-sm"
        >
          {notice}
        </p>
      )}
      <section className={`${panel} grid gap-3 sm:grid-cols-3`}>
        <label className="block text-sm">
          Period start
          <input
            type="date"
            value={periodStart}
            max={periodEnd}
            onChange={(event) => setPeriodStart(event.target.value)}
            className={field}
          />
        </label>
        <label className="block text-sm">
          Period end
          <input
            type="date"
            value={periodEnd}
            min={periodStart}
            onChange={(event) => setPeriodEnd(event.target.value)}
            className={field}
          />
        </label>
        <label className="block text-sm">
          Currency
          <input
            maxLength={3}
            pattern="[A-Z]{3}"
            value={currency}
            onChange={(event) => setCurrency(event.target.value.toUpperCase())}
            className={`${field} uppercase`}
          />
        </label>
      </section>
      <nav
        aria-label="BusinessPulse sections"
        className="flex flex-wrap gap-2 border-b border-[var(--color-border)] pb-3"
      >
        {(
          [
            "overview",
            "financial",
            "procurement",
            "delivery",
            "risk",
            "reports",
            "insights",
          ] as const
        ).map((item) => (
          <Button
            key={item}
            size="sm"
            variant={tab === item ? "primary" : "outline"}
            onClick={() => setTab(item)}
          >
            {item === "overview"
              ? "Executive overview"
              : item === "risk"
                ? "Discrepancy & risk"
                : humanize(item)}
          </Button>
        ))}
      </nav>

      {tab === "overview" && (
        <div className="space-y-5">
          {overview ? (
            <>
              <JsonPanel
                title={`Executive snapshot · ${overview.currency ?? currency}`}
                data={{
                  period: overview.period,
                  financial: overview.financial,
                  procurement: overview.procurement,
                  suppliers: overview.suppliers,
                  delivery: overview.delivery,
                }}
              />
              {sections
                .filter(
                  ([key]) => !["financial", "procurement", "suppliers", "delivery"].includes(key),
                )
                .map(([key, value]) => (
                  <JsonPanel key={key} title={humanize(key)} data={value} />
                ))}
            </>
          ) : (
            <section className={panel}>
              <h2 className="font-semibold">No executive snapshot is available</h2>
              <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
                The dashboard API may be unavailable or your role may not include
                analytics.dashboard.read.
              </p>
            </section>
          )}
        </div>
      )}
      {tab === "financial" && (
        <div className="space-y-5">
          {canFinancial ? (
            <>
              <JsonPanel title="Revenue and receipts" data={domainData.financial} />
              {overview?.financial != null && (
                <JsonPanel title="Financial summary" data={overview.financial} />
              )}
              {overview?.payments != null && (
                <JsonPanel title="Payments" data={overview.payments} />
              )}
              {overview?.reconciliation != null && (
                <JsonPanel title="Reconciliation" data={overview.reconciliation} />
              )}
            </>
          ) : (
            <JsonPanel
              title="Financial analytics"
              data={null}
              empty="Your role does not include financial analytics access."
            />
          )}
        </div>
      )}
      {tab === "procurement" && (
        <div className="space-y-5">
          {canProcurement ? (
            <>
              <JsonPanel title="Procurement performance" data={domainData.procurement} />
              {overview?.procurement != null && (
                <JsonPanel title="Procurement snapshot" data={overview.procurement} />
              )}
              {overview?.suppliers != null && (
                <JsonPanel title="Supplier intelligence" data={overview.suppliers} />
              )}
            </>
          ) : (
            <JsonPanel
              title="Procurement analytics"
              data={null}
              empty="Your role does not include procurement analytics access."
            />
          )}
        </div>
      )}
      {tab === "delivery" && (
        <div className="space-y-5">
          {canDelivery ? (
            <>
              <JsonPanel title="Delivery performance" data={domainData.delivery} />
              {overview?.delivery != null && (
                <JsonPanel title="Delivery snapshot" data={overview.delivery} />
              )}
            </>
          ) : (
            <JsonPanel
              title="Delivery analytics"
              data={null}
              empty="Your role does not include delivery analytics access."
            />
          )}
        </div>
      )}
      {tab === "risk" && (
        <div className="space-y-5">
          {canRisk ? (
            <>
              <JsonPanel title="Discrepancy analytics" data={domainData.risk} />
              {overview?.discrepancies != null && (
                <JsonPanel title="Discrepancy exposure" data={overview.discrepancies} />
              )}
              {overview?.forecasts != null && (
                <JsonPanel title="Forecast summary" data={overview.forecasts} />
              )}
            </>
          ) : (
            <JsonPanel
              title="Risk analytics"
              data={null}
              empty="Your role does not include discrepancy and risk analytics access."
            />
          )}
        </div>
      )}
      {tab === "reports" && (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-2">
            <form onSubmit={(event) => void createReport(event)} className={`${panel} space-y-3`}>
              <h2 className="text-lg font-semibold">Create report definition</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Describe the report with data sources, dimensions, and metric definitions as JSON
                arrays.
              </p>
              <label className="block text-sm">
                Code
                <input
                  required
                  pattern="[a-z0-9_]+"
                  maxLength={64}
                  value={reportForm.code}
                  onChange={(event) => setReportForm({ ...reportForm, code: event.target.value })}
                  className={field}
                />
              </label>
              <label className="block text-sm">
                Name
                <input
                  required
                  maxLength={255}
                  value={reportForm.name}
                  onChange={(event) => setReportForm({ ...reportForm, name: event.target.value })}
                  className={field}
                />
              </label>
              <label className="block text-sm">
                Type
                <select
                  value={reportForm.report_type}
                  onChange={(event) =>
                    setReportForm({ ...reportForm, report_type: event.target.value })
                  }
                  className={field}
                >
                  {[
                    "financial",
                    "procurement",
                    "supplier",
                    "payment",
                    "reconciliation",
                    "delivery",
                    "discrepancy",
                    "custom",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Data sources JSON
                <input
                  required
                  value={reportForm.data_sources}
                  onChange={(event) =>
                    setReportForm({ ...reportForm, data_sources: event.target.value })
                  }
                  className={`${field} font-mono text-xs`}
                />
              </label>
              <label className="block text-sm">
                Dimensions JSON
                <input
                  value={reportForm.dimensions}
                  onChange={(event) =>
                    setReportForm({ ...reportForm, dimensions: event.target.value })
                  }
                  className={`${field} font-mono text-xs`}
                />
              </label>
              <label className="block text-sm">
                Metrics JSON
                <textarea
                  rows={3}
                  value={reportForm.metrics}
                  onChange={(event) =>
                    setReportForm({ ...reportForm, metrics: event.target.value })
                  }
                  className={`${field} font-mono text-xs`}
                />
              </label>
              <Button type="submit" disabled={busy || !canReportManage}>
                Create report
              </Button>
            </form>
            <section className={`${panel} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Saved reports</h2>
              {reports.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Report</th>
                      <th className="py-2 pr-3">Type</th>
                      <th className="py-2 pr-3">Sources</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {reports.map((report) => (
                      <tr key={report.id}>
                        <td className="py-3 pr-3">
                          <strong>{report.name}</strong>
                          <div className="text-xs text-[var(--color-text-secondary)]">
                            {report.code}
                          </div>
                        </td>
                        <td className="py-3 pr-3 capitalize">{report.report_type}</td>
                        <td className="py-3 pr-3">{report.data_sources.join(", ")}</td>
                        <td className="py-3">
                          {canReportExecute && (
                            <Button
                              size="sm"
                              disabled={busy}
                              onClick={() => void executeReport(report)}
                            >
                              Run report
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No report definitions are available.
                </p>
              )}
            </section>
          </div>
          {reportResult && <JsonPanel title="Report execution result" data={reportResult} />}
        </div>
      )}
      {tab === "insights" && (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-2">
            <form
              onSubmit={(event) => void askBusinessPulse(event)}
              className={`${panel} space-y-3`}
            >
              <h2 className="text-lg font-semibold">Ask BusinessPulse</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Query analytics available to your organization role.
              </p>
              <label className="block text-sm">
                Question
                <textarea
                  required
                  minLength={1}
                  maxLength={1000}
                  rows={4}
                  value={queryText}
                  onChange={(event) => setQueryText(event.target.value)}
                  className={field}
                  placeholder="How did procurement and delivery performance change this period?"
                />
              </label>
              <Button type="submit" disabled={busy || !capabilities.has("analytics.insight.query")}>
                Run analytics query
              </Button>
            </form>
            <section className={`${panel} space-y-3`}>
              <h2 className="text-lg font-semibold">Executive summary</h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Generate a narrative for the selected reporting period.
              </p>
              <Button
                disabled={busy || !capabilities.has("analytics.insight.read")}
                onClick={() => void createExecutiveSummary()}
              >
                Generate summary
              </Button>
            </section>
          </div>
          <JsonPanel
            title="Insight result"
            data={insightResult}
            empty="Run a BusinessPulse question or generate an executive summary."
          />
        </div>
      )}
    </PageFrame>
  );
}
