// InvoiceTruth Dashboard Page
//
// P05-010 / P05-011 — Dashboard Information Architecture & API Integration
//
// STATUS: Implemented against the existing frontend foundation.
//
// This dashboard connects to real backend APIs where they exist:
//   - GET /api/v1/users/me — current user profile
//   - GET /api/v1/organizations/users/me/memberships — user's memberships
//   - GET /api/v1/organizations/{id} — organization details
//
// Documents Received uses an explicit UTC date range and the tenant-scoped DocumentHub table.
// Financial, reconciliation, workflow, and notification measures load from tenant-scoped source records.
//

import { useEffect, useState, type FormEvent } from "react";
import { useParams } from "react-router";

import { KPIGrid, type KPICardProps } from "@/components/dashboard/KPICard";
import { ActivityFeed } from "@/components/dashboard/ActivityFeed";
import { ActionCenter } from "@/components/dashboard/ActionCenter";
import {
  ReconciliationStatusChart,
  FinancialTrendChart,
  OutstandingWorkChart,
} from "@/components/dashboard/Charts";
import { EmptyState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";

const dashboardWidgetLabels = {
  documentsReceived: "Documents received",
  documentsAwaiting: "Documents awaiting processing",
  paymentObligations: "Open payment obligations",
  reconciliationKpi: "Reconciliation KPI",
  reconciliation: "Reconciliation summary",
  financialTrend: "Daily payment trends",
  outstandingWork: "Outstanding work",
  actionCenter: "Action center",
  recentActivity: "Recent activity",
} as const;

type DashboardWidget = keyof typeof dashboardWidgetLabels;
type DashboardVisibility = Record<DashboardWidget, boolean>;
const defaultDashboardVisibility = Object.fromEntries(
  Object.keys(dashboardWidgetLabels).map((key) => [key, true]),
) as DashboardVisibility;

export function DashboardPage() {
  const { orgSlug } = useParams<{ orgSlug: string }>();
  const { user } = useAuth();
  const { activeOrganization, loading: orgLoading } = useOrganization();
  const [dashboardVisibility, setDashboardVisibility] = useState<DashboardVisibility>(
    defaultDashboardVisibility,
  );
  const [preferenceStorageKey, setPreferenceStorageKey] = useState<string | null>(null);
  const [showPreferences, setShowPreferences] = useState(false);
  const [preferenceSaveStatus, setPreferenceSaveStatus] = useState<
    "idle" | "saving" | "saved" | "browser-only"
  >("idle");

  const [org, setOrg] = useState<{
    id: string;
    name: string;
    slug: string;
    status: string;
    country: string | null;
    timezone: string | null;
    default_currency: string | null;
  } | null>(null);
  const [orgLoadingState, setOrgLoadingState] = useState(true);
  const [orgError, setOrgError] = useState<string | null>(null);
  const [awaitingProcessing, setAwaitingProcessing] = useState<{
    organizationId: string;
    count: number | null;
    asOf: string | null;
    error: string | null;
  } | null>(null);
  const [periodStart, setPeriodStart] = useState(() => {
    const start = new Date();
    start.setUTCDate(start.getUTCDate() - 29);
    return start.toISOString().slice(0, 10);
  });
  const [periodEnd, setPeriodEnd] = useState(() => new Date().toISOString().slice(0, 10));
  const [receivedMetric, setReceivedMetric] = useState<{
    organizationId: string;
    count: number;
    periodStart: string;
    periodEnd: string;
    asOf: string;
  } | null>(null);
  const [receivedMetricStatus, setReceivedMetricStatus] = useState<"idle" | "loading" | "error">(
    "idle",
  );
  const [receivedMetricError, setReceivedMetricError] = useState<string | null>(null);
  const [summary, setSummary] = useState<{
    organizationId: string;
    metrics: Record<string, number | string | Record<string, string> | null>;
    error: string | null;
  } | null>(null);

  const currentPreferenceKey =
    user?.id && activeOrganization?.id
      ? `invoicetruth.dashboard.${user.id}.${activeOrganization.id}`
      : null;

  useEffect(() => {
    const organizationId = activeOrganization?.id;
    if (!currentPreferenceKey || !organizationId) {
      setPreferenceStorageKey(null);
      setDashboardVisibility(defaultDashboardVisibility);
      return;
    }
    const storageKey = currentPreferenceKey;
    setPreferenceStorageKey(null);
    let active = true;
    async function loadPreferences() {
      let next = defaultDashboardVisibility;
      try {
        const response = await apiClient.get<{ visible_sections: string[] }>(
          `/organizations/${organizationId}/dashboard/preferences`,
        );
        const visible = new Set(response.data.visible_sections);
        next = Object.fromEntries(
          Object.keys(dashboardWidgetLabels).map((key) => [key, visible.has(key)]),
        ) as DashboardVisibility;
      } catch {
        try {
          const stored = window.localStorage.getItem(storageKey);
          if (stored) {
            const parsed: unknown = JSON.parse(stored);
            if (parsed && typeof parsed === "object") {
              next = {
                ...defaultDashboardVisibility,
                ...Object.fromEntries(
                  Object.keys(dashboardWidgetLabels)
                    .filter((key) => typeof (parsed as Record<string, unknown>)[key] === "boolean")
                    .map((key) => [key, (parsed as Record<string, boolean>)[key]]),
                ),
              } as DashboardVisibility;
            }
          }
        } catch {
          next = defaultDashboardVisibility;
        }
      }
      if (active) {
        setDashboardVisibility(next);
        setPreferenceStorageKey(storageKey);
      }
    }
    void loadPreferences();
    return () => {
      active = false;
    };
  }, [activeOrganization?.id, currentPreferenceKey]);

  useEffect(() => {
    if (!currentPreferenceKey || preferenceStorageKey !== currentPreferenceKey) return;
    const visibleSections = Object.keys(dashboardWidgetLabels).filter(
      (key) => dashboardVisibility[key as DashboardWidget],
    );
    try {
      window.localStorage.setItem(currentPreferenceKey, JSON.stringify(dashboardVisibility));
    } catch {
      // Personalization stays usable in memory if browser storage is disabled.
    }
    const saveTimer = window.setTimeout(() => {
      setPreferenceSaveStatus("saving");
      void apiClient
        .put(`/organizations/${activeOrganization?.id}/dashboard/preferences`, {
          visible_sections: visibleSections,
        })
        .then(() => setPreferenceSaveStatus("saved"))
        .catch(() => setPreferenceSaveStatus("browser-only"));
    }, 250);
    return () => window.clearTimeout(saveTimer);
  }, [activeOrganization?.id, currentPreferenceKey, dashboardVisibility, preferenceStorageKey]);

  useEffect(() => {
    if (!orgSlug) return;

    let cancelled = false;
    const controller = new AbortController();
    async function loadOrg() {
      try {
        setOrgLoadingState(true);
        setOrgError(null);
        setOrg(null);
        setReceivedMetric(null);
        setReceivedMetricError(null);
        setReceivedMetricStatus("idle");
        setAwaitingProcessing(null);
        setSummary(null);
        const response = await fetch(`/api/v1/organizations/slug/${orgSlug}`, {
          credentials: "include",
          signal: controller.signal,
        });
        if (!response.ok) {
          if (!cancelled) {
            setOrgError(
              response.status === 404 ? "Organization not found" : "Failed to load organization",
            );
          }
          return;
        }
        const data = (await response.json()) as {
          id: string;
          name: string;
          slug: string;
          status: string;
          country: string | null;
          timezone: string | null;
          default_currency: string | null;
        };
        if (!cancelled) {
          setOrg(data);
        }
      } catch {
        if (!cancelled) {
          setOrgError("Failed to load organization");
        }
      } finally {
        if (!cancelled) {
          setOrgLoadingState(false);
        }
      }
    }

    void loadOrg();
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [orgSlug]);

  useEffect(() => {
    if (!org || org.slug !== orgSlug) return;
    const controller = new AbortController();
    fetch(
      `/api/v1/organizations/${org.id}/dashboard/summary?period_start=${periodStart}&period_end=${periodEnd}`,
      {
        credentials: "include",
        signal: controller.signal,
      },
    )
      .then(async (response) => {
        if (!response.ok) throw new Error("Dashboard summary could not be loaded.");
        return (await response.json()) as {
          metrics: Record<string, number | string | Record<string, string> | null>;
        };
      })
      .then((data) => setSummary({ organizationId: org.id, metrics: data.metrics, error: null }))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setSummary({
            organizationId: org.id,
            metrics: {},
            error:
              cause instanceof Error ? cause.message : "Dashboard summary could not be loaded.",
          });
        }
      });
    return () => controller.abort();
  }, [org, orgSlug, periodStart, periodEnd]);

  useEffect(() => {
    if (!org || org.slug !== orgSlug) return;
    const controller = new AbortController();
    fetch(`/api/v1/organizations/${org.id}/dashboard/metrics/documents-awaiting-processing`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Document processing status is unavailable.");
        return (await response.json()) as { count: number; as_of: string };
      })
      .then((data) =>
        setAwaitingProcessing({
          organizationId: org.id,
          count: data.count,
          asOf: data.as_of,
          error: null,
        }),
      )
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setAwaitingProcessing({
            organizationId: org.id,
            count: null,
            asOf: null,
            error:
              cause instanceof Error ? cause.message : "Document processing status is unavailable.",
          });
        }
      });
    return () => controller.abort();
  }, [org, orgSlug]);

  const loadDocumentsReceived = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!org || org.slug !== orgSlug || !periodStart || !periodEnd) return;
    setReceivedMetricStatus("loading");
    setReceivedMetricError(null);
    setReceivedMetric(null);
    const query = new URLSearchParams({ period_start: periodStart, period_end: periodEnd });
    try {
      const response = await fetch(
        `/api/v1/organizations/${org.id}/dashboard/metrics/documents-received?${query}`,
        { credentials: "include" },
      );
      if (response.status === 422) {
        throw new Error("The selected UTC date range is invalid.");
      }
      if (!response.ok) {
        throw new Error("The document count could not be loaded for this period.");
      }
      const data = (await response.json()) as { count: number; as_of: string };
      setReceivedMetric({
        organizationId: org.id,
        count: data.count,
        periodStart,
        periodEnd,
        asOf: data.as_of,
      });
      setReceivedMetricStatus("idle");
    } catch (cause) {
      setReceivedMetricStatus("error");
      setReceivedMetricError(
        cause instanceof Error ? cause.message : "The document count is unavailable.",
      );
    }
  };

  useEffect(() => {
    if (
      !org ||
      org.slug !== orgSlug ||
      receivedMetric?.organizationId === org.id ||
      receivedMetricStatus !== "idle"
    ) {
      return;
    }
    const controller = new AbortController();
    const query = new URLSearchParams({ period_start: periodStart, period_end: periodEnd });
    setReceivedMetricStatus("loading");
    fetch(`/api/v1/organizations/${org.id}/dashboard/metrics/documents-received?${query}`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok)
          throw new Error("The document count could not be loaded for this period.");
        return (await response.json()) as {
          count: number;
          period_start: string;
          period_end: string;
          as_of: string;
        };
      })
      .then((data) => {
        setReceivedMetric({
          organizationId: org.id,
          count: data.count,
          periodStart: data.period_start,
          periodEnd: data.period_end,
          asOf: data.as_of,
        });
        setReceivedMetricStatus("idle");
      })
      .catch((cause: unknown) => {
        if (controller.signal.aborted) return;
        setReceivedMetricError(
          cause instanceof Error ? cause.message : "The document count is unavailable.",
        );
        setReceivedMetricStatus("error");
      });
    return () => controller.abort();
  }, [org, orgSlug, periodStart, periodEnd, receivedMetric, receivedMetricStatus]);

  if (orgLoading || orgLoadingState) {
    return <LoadingState label="Loading workspace" />;
  }

  if (orgError || !org || !activeOrganization || activeOrganization.slug !== orgSlug) {
    return (
      <EmptyState
        title="Organization not available"
        description={orgError ?? "Unable to load organization data. Please try again."}
        action={
          <a
            href="/"
            className="inline-flex rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] hover:bg-[var(--color-action-hover)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Choose an organization
          </a>
        }
      />
    );
  }

  const kpiCards: { widget: DashboardWidget; card: KPICardProps }[] = [
    {
      widget: "documentsReceived",
      card: {
        label: "Documents Received",
        value: receivedMetric?.organizationId === org.id ? String(receivedMetric.count) : "\u2014",
        status: "normal",
        subtitle:
          receivedMetric?.organizationId === org.id
            ? `${receivedMetric.periodStart} to ${receivedMetric.periodEnd} (UTC) \u00b7 Updated ${new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(receivedMetric.asOf))} UTC`
            : receivedMetricStatus === "loading"
              ? "Loading the document count for this UTC period\u2026"
              : (receivedMetricError ??
                "Choose a UTC date range to load the uploaded document count."),
        href:
          awaitingProcessing?.organizationId === org.id && awaitingProcessing.count !== null
            ? `/t/${org.slug}/documents`
            : undefined,
      },
    },
    {
      widget: "documentsAwaiting",
      card: {
        label: "Documents Awaiting Processing",
        value:
          awaitingProcessing?.organizationId === org.id && awaitingProcessing.count !== null
            ? String(awaitingProcessing.count)
            : "\u2014",
        status: "normal",
        subtitle:
          awaitingProcessing?.organizationId === org.id && awaitingProcessing.asOf
            ? `Updated ${new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short", timeZone: "UTC" }).format(new Date(awaitingProcessing.asOf))} UTC`
            : awaitingProcessing?.organizationId === org.id
              ? (awaitingProcessing.error ?? "Document status is unavailable for your role.")
              : "Loading document status...",
        href:
          awaitingProcessing?.organizationId === org.id && awaitingProcessing.count !== null
            ? `/t/${org.slug}/documents`
            : undefined,
      },
    },
    {
      widget: "paymentObligations",
      card: {
        label: "Open Payment Obligations",
        value:
          summary?.organizationId === org.id && summary.metrics.open_obligations !== null
            ? String(summary.metrics.open_obligations)
            : "\u2014",
        subtitle:
          summary?.organizationId === org.id
            ? Object.entries(
                (summary.metrics.outstanding_amount_by_currency as
                  | Record<string, string>
                  | undefined) ?? {},
              )
                .map(([currency, amount]) => `${currency} ${amount}`)
                .join(" \u00b7 ") || "No outstanding balance"
            : (summary?.error ?? "Loading payment obligations\u2026"),
        href: `/t/${org.slug}/payments/obligations`,
      },
    },
    {
      widget: "reconciliationKpi",
      card: {
        label: "Unmatched Bank Transactions",
        value:
          summary?.organizationId === org.id && summary.metrics.unmatched_bank_transactions !== null
            ? String(summary.metrics.unmatched_bank_transactions)
            : "\u2014",
        subtitle:
          summary?.organizationId === org.id
            ? `${summary.metrics.reconciliation_exceptions ?? 0} unresolved exceptions`
            : (summary?.error ?? "Loading reconciliation status\u2026"),
        href: `/t/${org.slug}/payments/reconciliation`,
      },
    },
  ];

  return (
    <PageFrame
      breadcrumb={[{ label: org.name, to: `/t/${org.slug}` }, { label: "Overview" }]}
      title="Overview"
      description={`Financial evidence and reconciliation for ${org.name}`}
      actions={
        <button
          type="button"
          aria-expanded={showPreferences}
          aria-controls="dashboard-preferences"
          onClick={() => setShowPreferences((open) => !open)}
          className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
        >
          Customize dashboard
        </button>
      }
    >
      {showPreferences && (
        <fieldset
          id="dashboard-preferences"
          className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
        >
          <legend className="px-1 font-semibold text-[var(--color-text)]">
            Visible dashboard sections
          </legend>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {(Object.entries(dashboardWidgetLabels) as [DashboardWidget, string][]).map(
              ([widget, label]) => (
                <label
                  key={widget}
                  className="flex items-center gap-2 text-sm text-[var(--color-text)]"
                >
                  <input
                    type="checkbox"
                    checked={dashboardVisibility[widget]}
                    onChange={(event) =>
                      setDashboardVisibility((current) => ({
                        ...current,
                        [widget]: event.target.checked,
                      }))
                    }
                    className="h-4 w-4 accent-[var(--color-action)]"
                  />
                  {label}
                </label>
              ),
            )}
          </div>
          <p
            className="mt-3 text-xs text-[var(--color-text-muted)]"
            role="status"
            aria-live="polite"
          >
            {preferenceSaveStatus === "saving"
              ? "Saving your preferences..."
              : preferenceSaveStatus === "saved"
                ? "Saved to your account in this workspace."
                : preferenceSaveStatus === "browser-only"
                  ? "Saved in this browser. Server sync is unavailable."
                  : "Preferences are saved for your account and workspace."}
          </p>
        </fieldset>
      )}
      {/* Organization context card */}
      <div className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5 mb-6">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <h2 className="text-[16px] font-bold text-[var(--color-text)]">{org.name}</h2>
            <p className="text-[12px] text-[var(--color-text-secondary)]">
              Status:{" "}
              <span
                className={`text-[10px] font-semibold rounded-sm px-1.5 py-0.5 uppercase ${
                  org.status === "active"
                    ? "text-[var(--color-verified-text)] bg-[var(--color-verified-surface)]"
                    : org.status === "suspended"
                      ? "text-[var(--color-blocking-text)] bg-[var(--color-blocking-surface)]"
                      : "text-[var(--color-text-secondary)]"
                }`}
              >
                {org.status}
              </span>
              {org.country && (
                <span className="ml-2 text-[10px] text-[var(--color-text-muted)]">
                  {org.country}
                </span>
              )}
              {org.default_currency && (
                <span className="ml-2 text-[10px] tabular-nums text-[var(--color-text-muted)]">
                  {org.default_currency}
                </span>
              )}
            </p>
          </div>
        </div>
      </div>

      <form
        className="mb-4 flex flex-wrap items-end gap-3 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
        onSubmit={(event) => void loadDocumentsReceived(event)}
      >
        <div>
          <label
            htmlFor="dashboard-period-start"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            Period start (UTC)
          </label>
          <input
            id="dashboard-period-start"
            type="date"
            required
            value={periodStart}
            max={periodEnd}
            onChange={(event) => setPeriodStart(event.target.value)}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          />
        </div>
        <div>
          <label
            htmlFor="dashboard-period-end"
            className="mb-1 block text-xs font-medium text-[var(--color-text-secondary)]"
          >
            Period end (UTC)
          </label>
          <input
            id="dashboard-period-end"
            type="date"
            required
            value={periodEnd}
            min={periodStart}
            onChange={(event) => setPeriodEnd(event.target.value)}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          />
        </div>
        <button
          type="submit"
          disabled={receivedMetricStatus === "loading"}
          className="rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-medium text-[var(--color-action-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] disabled:opacity-60"
        >
          {receivedMetricStatus === "loading" ? "Loading..." : "Apply period"}
        </button>
        {receivedMetricError && (
          <p role="alert" className="text-sm text-[var(--color-blocking-text)]">
            {receivedMetricError}
          </p>
        )}
      </form>
      <p
        className="mb-4 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] px-4 py-3 text-sm leading-6 text-[var(--color-text-secondary)]"
        role="status"
      >
        Document and payment totals cover {periodStart} through {periodEnd} UTC. Open obligations
        and reconciliation show the current workspace status.
      </p>
      {/* KPI cards use tenant-scoped document and PayMatch measures. */}
      <KPIGrid
        cards={kpiCards.filter(({ widget }) => dashboardVisibility[widget]).map(({ card }) => card)}
      />

      {(dashboardVisibility.reconciliation ||
        dashboardVisibility.financialTrend ||
        dashboardVisibility.outstandingWork) && (
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {dashboardVisibility.reconciliation && (
            <div className="lg:col-span-4">
              <ReconciliationStatusChart
                organizationId={org.id}
                periodStart={periodStart}
                periodEnd={periodEnd}
              />
            </div>
          )}
          {dashboardVisibility.financialTrend && (
            <div className="lg:col-span-4">
              <FinancialTrendChart
                organizationId={org.id}
                periodStart={periodStart}
                periodEnd={periodEnd}
              />
            </div>
          )}
          {dashboardVisibility.outstandingWork && (
            <div className="lg:col-span-4">
              <OutstandingWorkChart
                organizationId={org.id}
                orgSlug={org.slug}
                periodStart={periodStart}
                periodEnd={periodEnd}
              />
            </div>
          )}
        </div>
      )}

      {(dashboardVisibility.actionCenter || dashboardVisibility.recentActivity) && (
        <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-12">
          {dashboardVisibility.actionCenter && (
            <div className="lg:col-span-4">
              <ActionCenter
                organizationId={org.id}
                orgSlug={org.slug}
                documentsHref={
                  awaitingProcessing?.organizationId === org.id && awaitingProcessing.count !== null
                    ? `/t/${org.slug}/documents`
                    : undefined
                }
              />
            </div>
          )}
          {dashboardVisibility.recentActivity && (
            <div className="lg:col-span-8">
              <ActivityFeed
                organizationId={org.id}
                orgSlug={org.slug}
                periodStart={
                  receivedMetric?.organizationId === org.id ? receivedMetric.periodStart : ""
                }
                periodEnd={
                  receivedMetric?.organizationId === org.id ? receivedMetric.periodEnd : ""
                }
              />
            </div>
          )}
        </div>
      )}
    </PageFrame>
  );
}
