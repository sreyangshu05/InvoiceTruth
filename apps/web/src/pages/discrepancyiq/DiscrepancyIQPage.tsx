import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatDate } from "@/lib/format";

type Finding = {
  id: string;
  finding_number: string;
  discrepancy_type_id: string;
  primary_entity_type: string;
  primary_entity_id: string;
  status: string;
  severity: string;
  impact_amount: string | null;
  impact_currency: string | null;
  potential_exposure_amount: string | null;
  evidence_summary: string | null;
  explanation: string | null;
  detected_at: string;
  resolution_type: string | null;
};
type Rule = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  discrepancy_type_id: string;
  rule_definition: Record<string, unknown>;
  severity: string;
  is_active: boolean;
  version: number;
  last_run_at: string | null;
};
type Run = {
  id: string;
  run_number: string;
  status: string;
  rules_executed: number;
  records_evaluated: number;
  findings_generated: number;
  errors: Array<Record<string, unknown>> | null;
  created_at: string;
  completed_at: string | null;
};
type Case = {
  id: string;
  case_number: string;
  title: string;
  description: string | null;
  priority: string;
  case_type: string;
  status: string;
  finding_ids: string[];
  due_date: string | null;
  updated_at: string;
};
type DiscrepancyType = {
  id: string;
  name: string;
  category_id: string;
  default_severity: string;
  is_active: boolean;
};
type Dashboard = {
  total_open_findings: number;
  critical_findings: number;
  high_severity_findings: number;
  pending_investigations: number;
  confirmed_financial_differences: string;
  potential_financial_exposure: string;
  unresolved_bank_transactions: number;
  procurement_discrepancies: number;
  delivery_discrepancies: number;
  payment_discrepancies: number;
  false_positive_rate: string | null;
  average_resolution_time_hours: string | null;
  recurring_issues_count: number;
  findings_by_category: Record<string, number>;
  findings_by_severity: Record<string, number>;
  findings_by_status: Record<string, number>;
  findings_by_detection_method: Record<string, number>;
};
type Tab = "overview" | "findings" | "detection" | "investigations";

const api = "/discrepancyiq";
const card =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const input =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const resolutionTypes = [
  "corrected",
  "supplier_clarified",
  "credit_note_issued",
  "refund_requested",
  "allocation_adjusted",
  "escalated",
  "accepted_exception",
  "closed_no_action",
  "other",
];
const findingStatuses = [
  "pending_review",
  "under_investigation",
  "confirmed",
  "not_a_discrepancy",
  "false_positive",
  "requires_info",
  "action_required",
  "resolved",
  "closed",
  "reopened",
];
const caseStatuses = [
  "open",
  "assigned",
  "under_investigation",
  "pending_info",
  "pending_decision",
  "resolved",
  "closed",
  "reopened",
];

function errorText(error: unknown, fallback: string) {
  const response = (error as { response?: { data?: { detail?: string; title?: string } } })
    ?.response?.data;
  return response?.detail ?? response?.title ?? (error instanceof Error ? error.message : fallback);
}
function money(amount: string | null | undefined, currency?: string | null) {
  if (amount == null) return "—";
  const value = Number(amount);
  return Number.isFinite(value)
    ? `${currency ?? ""} ${value.toLocaleString(undefined, { maximumFractionDigits: 2 })}`.trim()
    : `${currency ?? ""} ${amount}`.trim();
}
function label(value: string) {
  return value.replaceAll("_", " ");
}

export function DiscrepancyIQPage() {
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [tab, setTab] = useState<Tab>("overview");
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [findings, setFindings] = useState<Finding[]>([]);
  const [rules, setRules] = useState<Rule[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [cases, setCases] = useState<Case[]>([]);
  const [types, setTypes] = useState<DiscrepancyType[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [selectedFinding, setSelectedFinding] = useState<string>("");
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [caseForm, setCaseForm] = useState({ title: "", description: "", priority: "normal" });
  const [resolution, setResolution] = useState({ type: "corrected", summary: "" });
  const [newRule, setNewRule] = useState({
    code: "",
    name: "",
    discrepancy_type_id: "",
    rule_type: "duplicate_invoice",
    severity: "medium",
    description: "",
  });

  const canRead = capabilities.has("discrepancy.read");
  const canDetect = capabilities.has("discrepancy.detect");
  const canConfigure = capabilities.has("discrepancy.configure");
  const canInvestigate = capabilities.has("discrepancy.investigate");
  const canManage = capabilities.has("discrepancy.manage");

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (!canRead) throw new Error("Your organization role does not include discrepancy.read.");
      const [dashboardResult, findingResult, ruleResult, runResult, caseResult, typeResult] =
        await Promise.allSettled([
          apiClient.get<Dashboard>(`${api}/findings/dashboard`),
          apiClient.get<Finding[]>(`${api}/findings?page=1&page_size=100`),
          apiClient.get<Rule[]>(`${api}/detection-rules?page=1&page_size=100`),
          apiClient.get<Run[]>(`${api}/detection-runs?page=1&page_size=50`),
          apiClient.get<Case[]>(`${api}/investigations/cases?page=1&page_size=100`),
          apiClient.get<DiscrepancyType[]>(`${api}/taxonomy/types?is_active=true`),
        ]);
      if (dashboardResult.status === "fulfilled") setDashboard(dashboardResult.value.data);
      else setDashboard(null);
      if (findingResult.status === "fulfilled") setFindings(findingResult.value.data);
      else setFindings([]);
      if (ruleResult.status === "fulfilled") setRules(ruleResult.value.data);
      else setRules([]);
      if (runResult.status === "fulfilled") setRuns(runResult.value.data);
      else setRuns([]);
      if (caseResult.status === "fulfilled") setCases(caseResult.value.data);
      else setCases([]);
      if (typeResult.status === "fulfilled") setTypes(typeResult.value.data);
      else setTypes([]);
      const failed = [
        dashboardResult,
        findingResult,
        ruleResult,
        runResult,
        caseResult,
        typeResult,
      ].filter((result) => result.status === "rejected").length;
      if (failed === 6)
        throw new Error(
          "DiscrepancyIQ data could not be loaded. Check your organization session and API availability.",
        );
      if (failed)
        setNotice(
          "Some data areas are unavailable for your role or current backend setup. Available areas remain usable.",
        );
    } catch (cause) {
      setError(errorText(cause, "Could not load DiscrepancyIQ."));
    } finally {
      setLoading(false);
    }
  }, [canRead]);

  useEffect(() => {
    if (!capabilitiesLoading) void load();
  }, [capabilitiesLoading, load]);
  useEffect(() => {
    if (!newRule.discrepancy_type_id && types.length)
      setNewRule((current) => ({ ...current, discrepancy_type_id: types[0].id }));
  }, [types, newRule.discrepancy_type_id]);

  const visibleFindings = useMemo(
    () =>
      findings.filter(
        (finding) =>
          (!statusFilter || finding.status === statusFilter) &&
          (!severityFilter || finding.severity === severityFilter),
      ),
    [findings, statusFilter, severityFilter],
  );
  const actionableRules = rules.filter((rule) => rule.is_active);
  const selected = findings.find((finding) => finding.id === selectedFinding) ?? null;

  async function runDetection() {
    if (!actionableRules.length) {
      setNotice("Enable at least one detection rule before running a scan.");
      return;
    }
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      const result = await apiClient.post<Run>(`${api}/detection-runs`, {
        triggered_by: "manual",
        rule_ids: actionableRules.map((rule) => rule.id),
      });
      setNotice(
        `Detection ${result.data.run_number} finished with ${result.data.findings_generated} finding(s).`,
      );
      await load();
    } catch (cause) {
      setError(errorText(cause, "Detection run failed."));
    } finally {
      setBusy(false);
    }
  }

  async function updateFinding(finding: Finding, status: string) {
    setBusy(true);
    setError(null);
    try {
      await apiClient.patch(`${api}/findings/${finding.id}`, { status });
      setNotice(`${finding.finding_number} updated to ${label(status)}.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Finding update failed."));
    } finally {
      setBusy(false);
    }
  }

  async function createCase(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) {
      setError("Choose a finding to attach to this investigation.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`${api}/investigations/cases`, {
        title: caseForm.title,
        description: caseForm.description || null,
        priority: caseForm.priority,
        case_type: "discrepancy",
        finding_ids: [selected.id],
      });
      setCaseForm({ title: "", description: "", priority: "normal" });
      setNotice(`Investigation opened for ${selected.finding_number}.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not create investigation."));
    } finally {
      setBusy(false);
    }
  }

  async function resolveFinding(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected || !resolution.summary.trim()) return;
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`${api}/investigations/findings/${selected.id}/resolve`, {
        finding_id: selected.id,
        resolution_type: resolution.type,
        resolution_summary: resolution.summary,
        resolved_amount: selected.impact_amount,
        resolved_currency: selected.impact_currency,
        requires_approval: false,
      });
      setResolution({ type: "corrected", summary: "" });
      setNotice(`${selected.finding_number} resolution recorded.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not record resolution."));
    } finally {
      setBusy(false);
    }
  }

  async function setCaseStatus(item: Case, status: string) {
    setBusy(true);
    setError(null);
    try {
      await apiClient.patch(`${api}/investigations/cases/${item.id}`, { status });
      setNotice(`${item.case_number} updated to ${label(status)}.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not update investigation."));
    } finally {
      setBusy(false);
    }
  }

  async function createRule(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!newRule.discrepancy_type_id) {
      setError("Create or enable a discrepancy type before adding a rule.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`${api}/detection-rules`, {
        code: newRule.code.trim(),
        name: newRule.name.trim(),
        description: newRule.description || null,
        discrepancy_type_id: newRule.discrepancy_type_id,
        rule_definition: { rule_type: newRule.rule_type },
        severity: newRule.severity,
        confidence_weight: "1",
        is_active: true,
      });
      setNewRule((current) => ({ ...current, code: "", name: "", description: "" }));
      setNotice("Detection rule created and enabled.");
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not create detection rule."));
    } finally {
      setBusy(false);
    }
  }

  async function toggleRule(rule: Rule) {
    setBusy(true);
    setError(null);
    try {
      await apiClient.patch(`${api}/detection-rules/${rule.id}`, { is_active: !rule.is_active });
      setNotice(`${rule.name} ${rule.is_active ? "paused" : "enabled"}.`);
      await load();
    } catch (cause) {
      setError(errorText(cause, "Could not update detection rule."));
    } finally {
      setBusy(false);
    }
  }

  if (capabilitiesLoading || loading)
    return (
      <PageFrame
        title="DiscrepancyIQ"
        description="Detect, review, and resolve operational and financial discrepancies."
      >
        <LoadingState />
      </PageFrame>
    );
  if (error && !findings.length && !rules.length && !cases.length)
    return (
      <PageFrame
        title="DiscrepancyIQ"
        description="Detect, review, and resolve operational and financial discrepancies."
      >
        <ErrorState
          title="DiscrepancyIQ unavailable"
          description={error}
          onRetry={() => void load()}
        />
      </PageFrame>
    );

  const metric = (title: string, value: string | number) => (
    <article className={card}>
      <p className="text-sm text-[var(--color-text-secondary)]">{title}</p>
      <p className="mt-2 text-2xl font-bold">{value}</p>
    </article>
  );
  return (
    <PageFrame
      title="DiscrepancyIQ"
      description="Detect, review, and resolve operational and financial discrepancies."
      actions={
        <Button variant="outline" onClick={() => void load()} disabled={busy}>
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
      {!canRead && (
        <p role="alert" className="rounded border border-amber-300 bg-amber-50 p-4 text-sm">
          Your organization role does not grant discrepancy.read access.
        </p>
      )}
      <nav
        aria-label="DiscrepancyIQ sections"
        className="flex flex-wrap gap-2 border-b border-[var(--color-border)] pb-3"
      >
        {(["overview", "findings", "detection", "investigations"] as const).map((item) => (
          <Button
            key={item}
            size="sm"
            variant={tab === item ? "primary" : "outline"}
            onClick={() => setTab(item)}
          >
            {item === "overview"
              ? "Overview"
              : item === "findings"
                ? `Findings (${findings.length})`
                : item === "detection"
                  ? "Detection rules"
                  : `Investigations (${cases.length})`}
          </Button>
        ))}
      </nav>

      {tab === "overview" && (
        <div className="space-y-5">
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metric(
              "Open findings",
              dashboard?.total_open_findings ??
                findings.filter(
                  (item) =>
                    !["resolved", "closed", "false_positive", "not_a_discrepancy"].includes(
                      item.status,
                    ),
                ).length,
            )}
            {metric(
              "Critical findings",
              dashboard?.critical_findings ??
                findings.filter((item) => item.severity === "critical").length,
            )}
            {metric(
              "High severity",
              dashboard?.high_severity_findings ??
                findings.filter((item) => item.severity === "high").length,
            )}
            {metric(
              "Open investigations",
              dashboard?.pending_investigations ??
                cases.filter((item) => !["resolved", "closed"].includes(item.status)).length,
            )}
            {metric(
              "Confirmed difference",
              money(dashboard?.confirmed_financial_differences ?? "0"),
            )}
            {metric("Potential exposure", money(dashboard?.potential_financial_exposure ?? "0"))}
            {metric(
              "False positive rate",
              dashboard?.false_positive_rate == null ? "—" : `${dashboard.false_positive_rate}%`,
            )}
            {metric("Recurring issues", dashboard?.recurring_issues_count ?? 0)}
          </section>
          <section className="grid gap-5 xl:grid-cols-2">
            <div className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Latest findings</h2>
              {findings.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Finding</th>
                      <th className="py-2 pr-3">Severity</th>
                      <th className="py-2 pr-3">Impact</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {findings.slice(0, 8).map((item) => (
                      <tr key={item.id}>
                        <td className="py-3 pr-3 font-medium">{item.finding_number}</td>
                        <td className="py-3 pr-3 capitalize">{item.severity}</td>
                        <td className="py-3 pr-3">
                          {money(item.impact_amount, item.impact_currency)}
                        </td>
                        <td className="py-3 capitalize">{label(item.status)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No findings yet. Run enabled detection rules to inspect organization records.
                </p>
              )}
            </div>
            <div className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Recent detection runs</h2>
              {runs.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Run</th>
                      <th className="py-2 pr-3">Started</th>
                      <th className="py-2 pr-3">Records</th>
                      <th className="py-2">Findings</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {runs.slice(0, 8).map((run) => (
                      <tr key={run.id}>
                        <td className="py-3 pr-3 font-medium">
                          {run.run_number}
                          <span className="ml-2 capitalize text-[var(--color-text-secondary)]">
                            {run.status}
                          </span>
                        </td>
                        <td className="py-3 pr-3">{formatDate(run.created_at)}</td>
                        <td className="py-3 pr-3">{run.records_evaluated}</td>
                        <td className="py-3">{run.findings_generated}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No detection runs have been recorded.
                </p>
              )}
              <div className="mt-4">
                {canDetect && (
                  <Button
                    disabled={busy || !actionableRules.length}
                    onClick={() => void runDetection()}
                  >
                    {busy
                      ? "Running…"
                      : `Run ${actionableRules.length} active rule${actionableRules.length === 1 ? "" : "s"}`}
                  </Button>
                )}
              </div>
            </div>
          </section>
        </div>
      )}

      {tab === "findings" && (
        <div className="space-y-5">
          <section className={`${card} grid gap-4 sm:grid-cols-3`}>
            <label className="block text-sm">
              Finding status
              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
                className={input}
              >
                <option value="">All statuses</option>
                {findingStatuses.map((value) => (
                  <option key={value} value={value}>
                    {label(value)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Severity
              <select
                value={severityFilter}
                onChange={(event) => setSeverityFilter(event.target.value)}
                className={input}
              >
                <option value="">All severities</option>
                {["informational", "low", "medium", "high", "critical"].map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Selected finding
              <select
                value={selectedFinding}
                onChange={(event) => setSelectedFinding(event.target.value)}
                className={input}
              >
                <option value="">Choose finding for actions</option>
                {visibleFindings.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.finding_number} · {item.severity} · {label(item.status)}
                  </option>
                ))}
              </select>
            </label>
          </section>
          <section className={`${card} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Finding register</h2>
            {visibleFindings.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Finding / entity</th>
                    <th className="py-2 pr-3">Severity</th>
                    <th className="py-2 pr-3">Impact / exposure</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2">Detected</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {visibleFindings.map((item) => (
                    <tr
                      key={item.id}
                      onClick={() => setSelectedFinding(item.id)}
                      className={`cursor-pointer ${selectedFinding === item.id ? "bg-[var(--color-verified-surface)]" : ""}`}
                    >
                      <td className="max-w-xs py-3 pr-3">
                        <strong>{item.finding_number}</strong>
                        <div className="truncate text-xs text-[var(--color-text-secondary)]">
                          {item.evidence_summary ??
                            item.explanation ??
                            `${label(item.primary_entity_type)} · ${item.primary_entity_id}`}
                        </div>
                      </td>
                      <td className="py-3 pr-3 capitalize">{item.severity}</td>
                      <td className="py-3 pr-3">
                        {money(item.impact_amount, item.impact_currency)}
                        <div className="text-xs text-[var(--color-text-secondary)]">
                          Exposure {money(item.potential_exposure_amount, item.impact_currency)}
                        </div>
                      </td>
                      <td className="py-3 pr-3 capitalize">{label(item.status)}</td>
                      <td className="py-3">{formatDate(item.detected_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-7 text-center text-sm text-[var(--color-text-secondary)]">
                No findings match these filters.
              </p>
            )}
          </section>
          {selected && (
            <section className={`${card} grid gap-5 xl:grid-cols-3`}>
              <div className="xl:col-span-3">
                <h2 className="text-lg font-semibold">
                  {selected.finding_number} · {label(selected.primary_entity_type)}
                </h2>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                  {selected.explanation ??
                    selected.evidence_summary ??
                    `Entity ${selected.primary_entity_id}`}
                </p>
              </div>
              <div className="space-y-3">
                <h3 className="font-semibold">Review decision</h3>
                <label className="block text-sm">
                  Status
                  <select
                    value={selected.status}
                    onChange={(event) => void updateFinding(selected, event.target.value)}
                    disabled={busy || !canInvestigate}
                    className={input}
                  >
                    {findingStatuses.map((value) => (
                      <option key={value} value={value}>
                        {label(value)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <form onSubmit={(event) => void createCase(event)} className="space-y-3">
                <h3 className="font-semibold">Open investigation</h3>
                <label className="block text-sm">
                  Case title
                  <input
                    required
                    maxLength={255}
                    value={caseForm.title}
                    onChange={(event) => setCaseForm({ ...caseForm, title: event.target.value })}
                    className={input}
                  />
                </label>
                <label className="block text-sm">
                  Priority
                  <select
                    value={caseForm.priority}
                    onChange={(event) => setCaseForm({ ...caseForm, priority: event.target.value })}
                    className={input}
                  >
                    <option>low</option>
                    <option>normal</option>
                    <option>high</option>
                    <option>urgent</option>
                  </select>
                </label>
                <label className="block text-sm">
                  Investigation context
                  <textarea
                    rows={2}
                    value={caseForm.description}
                    onChange={(event) =>
                      setCaseForm({ ...caseForm, description: event.target.value })
                    }
                    className={input}
                  />
                </label>
                <Button type="submit" disabled={busy || !canInvestigate}>
                  Create case
                </Button>
              </form>
              <form onSubmit={(event) => void resolveFinding(event)} className="space-y-3">
                <h3 className="font-semibold">Record resolution</h3>
                <label className="block text-sm">
                  Resolution type
                  <select
                    value={resolution.type}
                    onChange={(event) => setResolution({ ...resolution, type: event.target.value })}
                    className={input}
                  >
                    {resolutionTypes.map((value) => (
                      <option key={value} value={value}>
                        {label(value)}
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  Resolution summary
                  <textarea
                    required
                    minLength={1}
                    rows={3}
                    value={resolution.summary}
                    onChange={(event) =>
                      setResolution({ ...resolution, summary: event.target.value })
                    }
                    className={input}
                  />
                </label>
                <Button type="submit" disabled={busy || !canManage}>
                  Record resolution
                </Button>
              </form>
            </section>
          )}
        </div>
      )}

      {tab === "detection" && (
        <div className="space-y-5">
          <section className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
            <form onSubmit={(event) => void createRule(event)} className={`${card} space-y-3`}>
              <div>
                <h2 className="text-lg font-semibold">Configure a detection rule</h2>
                <p className="text-sm text-[var(--color-text-secondary)]">
                  Choose an available deterministic detector and discrepancy type.
                </p>
              </div>
              <label className="block text-sm">
                Rule code
                <input
                  required
                  maxLength={64}
                  pattern="[A-Za-z0-9_-]+"
                  value={newRule.code}
                  onChange={(event) => setNewRule({ ...newRule, code: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Rule name
                <input
                  required
                  maxLength={128}
                  value={newRule.name}
                  onChange={(event) => setNewRule({ ...newRule, name: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Discrepancy type
                <select
                  required
                  value={newRule.discrepancy_type_id}
                  onChange={(event) =>
                    setNewRule({ ...newRule, discrepancy_type_id: event.target.value })
                  }
                  className={input}
                >
                  <option value="">Select type</option>
                  {types.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Detector
                <select
                  value={newRule.rule_type}
                  onChange={(event) => setNewRule({ ...newRule, rule_type: event.target.value })}
                  className={input}
                >
                  {[
                    "invoice_po_amount",
                    "invoice_po_quantity",
                    "invoice_delivery",
                    "payment_invoice",
                    "bank_settlement",
                    "duplicate_invoice",
                    "duplicate_payment",
                    "tax_calculation",
                    "supplier_identity",
                    "outstanding_balance",
                  ].map((value) => (
                    <option key={value} value={value}>
                      {label(value)}
                    </option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Severity
                <select
                  value={newRule.severity}
                  onChange={(event) => setNewRule({ ...newRule, severity: event.target.value })}
                  className={input}
                >
                  {["informational", "low", "medium", "high", "critical"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Description
                <input
                  maxLength={500}
                  value={newRule.description}
                  onChange={(event) => setNewRule({ ...newRule, description: event.target.value })}
                  className={input}
                />
              </label>
              <Button type="submit" disabled={busy || !canConfigure || types.length === 0}>
                Create rule
              </Button>
              {types.length === 0 && (
                <p className="text-xs text-amber-800">
                  No discrepancy types are visible. Taxonomy read access or seeded types may be
                  required.
                </p>
              )}
            </form>
            <div className={`${card} overflow-x-auto`}>
              <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">Detection rules</h2>
                  <p className="text-sm text-[var(--color-text-secondary)]">
                    {actionableRules.length} enabled · {rules.length} total
                  </p>
                </div>
                <Button
                  disabled={busy || !canDetect || !actionableRules.length}
                  onClick={() => void runDetection()}
                >
                  {busy ? "Running…" : "Run enabled rules"}
                </Button>
              </div>
              {rules.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Rule</th>
                      <th className="py-2 pr-3">Detector</th>
                      <th className="py-2 pr-3">Severity</th>
                      <th className="py-2 pr-3">State</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {rules.map((rule) => (
                      <tr key={rule.id}>
                        <td className="py-3 pr-3">
                          <strong>{rule.name}</strong>
                          <div className="text-xs text-[var(--color-text-secondary)]">
                            {rule.code} · v{rule.version}
                          </div>
                        </td>
                        <td className="py-3 pr-3">
                          {label(String(rule.rule_definition.rule_type ?? "custom"))}
                        </td>
                        <td className="py-3 pr-3 capitalize">{rule.severity}</td>
                        <td className="py-3 pr-3">{rule.is_active ? "Enabled" : "Paused"}</td>
                        <td className="py-3">
                          <Button
                            size="sm"
                            variant="outline"
                            disabled={busy || !canConfigure}
                            onClick={() => void toggleRule(rule)}
                          >
                            {rule.is_active ? "Pause" : "Enable"}
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-8 text-sm text-[var(--color-text-secondary)]">
                  No detection rules are configured for this organization.
                </p>
              )}
            </div>
          </section>
          <section className={`${card} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Detection history</h2>
            {runs.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Run</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Rules</th>
                    <th className="py-2 pr-3">Records</th>
                    <th className="py-2 pr-3">Findings</th>
                    <th className="py-2">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {runs.map((run) => (
                    <tr key={run.id}>
                      <td className="py-3 pr-3 font-medium">{run.run_number}</td>
                      <td className="py-3 pr-3 capitalize">
                        {run.status}
                        {run.errors?.length ? ` · ${run.errors.length} error(s)` : ""}
                      </td>
                      <td className="py-3 pr-3">{run.rules_executed}</td>
                      <td className="py-3 pr-3">{run.records_evaluated}</td>
                      <td className="py-3 pr-3">{run.findings_generated}</td>
                      <td className="py-3">{formatDate(run.completed_at ?? run.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                Run history will appear here.
              </p>
            )}
          </section>
        </div>
      )}

      {tab === "investigations" && (
        <div className="space-y-5">
          <section className={`${card} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Investigation cases</h2>
            {cases.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Case</th>
                    <th className="py-2 pr-3">Priority</th>
                    <th className="py-2 pr-3">Findings</th>
                    <th className="py-2 pr-3">Due</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {cases.map((item) => (
                    <tr key={item.id}>
                      <td className="max-w-sm py-3 pr-3">
                        <strong>{item.case_number}</strong>
                        <div>{item.title}</div>
                        {item.description && (
                          <div className="truncate text-xs text-[var(--color-text-secondary)]">
                            {item.description}
                          </div>
                        )}
                      </td>
                      <td className="py-3 pr-3 capitalize">{item.priority}</td>
                      <td className="py-3 pr-3">{item.finding_ids.length}</td>
                      <td className="py-3 pr-3">
                        {item.due_date ? formatDate(item.due_date) : "—"}
                      </td>
                      <td className="py-3">
                        <select
                          aria-label={`Status for ${item.case_number}`}
                          value={item.status}
                          onChange={(event) => void setCaseStatus(item, event.target.value)}
                          disabled={busy || !canInvestigate}
                          className="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1"
                        >
                          {caseStatuses.map((value) => (
                            <option key={value} value={value}>
                              {label(value)}
                            </option>
                          ))}
                        </select>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
                No investigation cases are open. Select a finding in the Findings section to start
                one.
              </p>
            )}
          </section>
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metric("Procurement", dashboard?.procurement_discrepancies ?? 0)}
            {metric("Delivery", dashboard?.delivery_discrepancies ?? 0)}
            {metric("Payments", dashboard?.payment_discrepancies ?? 0)}
            {metric("Unresolved bank transactions", dashboard?.unresolved_bank_transactions ?? 0)}
          </section>
        </div>
      )}
    </PageFrame>
  );
}
