import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { apiClient } from "@/lib/api";

type Tab =
  | "overview"
  | "tenants"
  | "users"
  | "memberships"
  | "sessions"
  | "incidents"
  | "security"
  | "audit"
  | "monitoring"
  | "jobs"
  | "dependencies"
  | "storage"
  | "recovery"
  | "configuration"
  | "feature-flags"
  | "maintenance"
  | "roles"
  | "support"
  | "analytics"
  | "billing";
type Row = Record<string, unknown>;
type PendingAction = {
  kind: string;
  id: string;
  operation: string;
  label: string;
  subject: string;
  userId?: string;
  organizationId?: string;
};

const tabs: { id: Tab; label: string; path: string; description: string }[] = [
  {
    id: "overview",
    label: "Overview",
    path: "/dashboard",
    description: "Platform health and operational summary.",
  },
  {
    id: "tenants",
    label: "Organizations",
    path: "/tenants?limit=100",
    description: "Organization lifecycle and operational metadata.",
  },
  {
    id: "users",
    label: "Users",
    path: "/users?limit=100",
    description: "Account status, verification and platform user records.",
  },
  {
    id: "memberships",
    label: "Memberships",
    path: "/memberships?limit=100",
    description: "Organization membership access and revocation.",
  },
  {
    id: "sessions",
    label: "Admin sessions",
    path: "/admin-sessions?limit=100",
    description: "Review and revoke privileged administrative sessions.",
  },
  {
    id: "incidents",
    label: "Incidents",
    path: "/incidents?limit=100",
    description: "Security and service incidents requiring response.",
  },
  {
    id: "security",
    label: "Security policies",
    path: "/security/policies",
    description: "Platform security policy configuration.",
  },
  {
    id: "audit",
    label: "Audit log",
    path: "/audit/events?limit=100",
    description: "Append-only administrative event history.",
  },
  {
    id: "monitoring",
    label: "Monitoring",
    path: "/monitoring/health",
    description: "Service health and dependency status.",
  },
  {
    id: "jobs",
    label: "Background jobs",
    path: "/jobs/failed?limit=100",
    description: "Inspect failed jobs and retry safe work.",
  },
  {
    id: "dependencies",
    label: "Dependencies",
    path: "/monitoring/dependencies",
    description: "External provider and infrastructure checks.",
  },
  {
    id: "storage",
    label: "Storage & backup",
    path: "/storage/status",
    description: "Storage capacity and backup readiness.",
  },
  {
    id: "recovery",
    label: "Disaster recovery",
    path: "/disaster-recovery/plan",
    description: "Recovery readiness and operational plan.",
  },
  {
    id: "configuration",
    label: "Configuration",
    path: "/configurations",
    description: "Versioned platform configuration values.",
  },
  {
    id: "feature-flags",
    label: "Feature flags",
    path: "/feature-flags",
    description: "Platform feature gate inventory and rollout controls.",
  },
  {
    id: "maintenance",
    label: "Maintenance",
    path: "/maintenance-windows",
    description: "Schedule, track and cancel service maintenance.",
  },
  {
    id: "roles",
    label: "Access control",
    path: "/roles",
    description: "Platform roles, permissions and role lifecycle.",
  },
  {
    id: "support",
    label: "Support access",
    path: "",
    description: "Time-limited, auditable support grants.",
  },
  {
    id: "analytics",
    label: "Platform analytics",
    path: "/analytics/platform",
    description: "Organization, user, activity and module adoption metrics.",
  },
  {
    id: "billing",
    label: "Billing operations",
    path: "/billing/subscriptions?limit=100",
    description: "Platform subscription status and usage analytics.",
  },
];

const metricLabels: Record<string, string> = {
  total_organizations: "Organizations",
  active_tenants: "Active organizations",
  suspended_tenants: "Suspended organizations",
  active_users: "Active users",
  admin_sessions: "Admin sessions",
  security_alerts: "Security alerts",
  failed_background_jobs: "Failed jobs",
  integration_failures: "Integration failures",
  active_incidents: "Active incidents",
  platform_health: "Platform health",
  backup_status: "Backup status",
};

const inputClass =
  "mt-1 block w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text)] focus:outline-none focus:ring-2 focus:ring-[var(--color-focus)]";
const buttonClass =
  "rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-semibold text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)] disabled:cursor-not-allowed disabled:opacity-50";

function asRows(data: unknown): Row[] {
  if (Array.isArray(data))
    return data.filter((value): value is Row => Boolean(value) && typeof value === "object");
  if (data && typeof data === "object") {
    for (const value of Object.values(data as Row)) {
      if (Array.isArray(value))
        return value.filter((entry): entry is Row => Boolean(entry) && typeof entry === "object");
    }
  }
  return [];
}

function readable(value: unknown): string {
  if (value == null || value === "") return "—";
  if (typeof value === "object") return JSON.stringify(value);
  return String(value);
}

function displayKey(key: string): string {
  return key.replaceAll("_", " ").replace(/\b\w/g, (letter) => letter.toUpperCase());
}

function toLocalInput(value: unknown): string {
  if (typeof value !== "string") return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Date(date.getTime() - date.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}

function errorDetail(cause: unknown, fallback: string): string {
  const error = cause as { response?: { status?: number; data?: { detail?: string } } };
  if (error.response?.status === 403)
    return "Your platform role does not allow this action. Ask an administrator to grant the required capability.";
  return error.response?.data?.detail || fallback;
}

export function AdminControlPage() {
  const [active, setActive] = useState<Tab>("overview");
  const [data, setData] = useState<unknown>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [query, setQuery] = useState("");
  const [connectionId, setConnectionId] = useState("");
  const [connectionInput, setConnectionInput] = useState("");
  const [supportView, setSupportView] = useState<"requests" | "sessions" | "diagnostic">(
    "requests",
  );
  const [supportRequestForm, setSupportRequestForm] = useState({
    reason: "",
    requested_permissions: "documents.read",
  });
  const [pendingAction, setPendingAction] = useState<PendingAction | null>(null);
  const [tenantEdit, setTenantEdit] = useState<{
    id: string;
    name: string;
    country: string;
    timezone: string;
    default_currency: string;
  } | null>(null);
  const [incidentEdit, setIncidentEdit] = useState<{
    id: string;
    title: string;
    assigned_to_user_id: string;
  } | null>(null);
  const [reason, setReason] = useState("");
  const [actionError, setActionError] = useState("");
  const [actionBusy, setActionBusy] = useState(false);
  const [refreshKey, setRefreshKey] = useState(0);
  const [formError, setFormError] = useState("");
  const [formBusy, setFormBusy] = useState(false);
  const [configEdit, setConfigEdit] = useState<{
    key: string;
    value: string;
    changeReason: string;
  } | null>(null);
  const [incidentForm, setIncidentForm] = useState({
    title: "",
    description: "",
    severity: "medium",
    category: "infrastructure",
  });
  const [flagForm, setFlagForm] = useState({
    key: "",
    name: "",
    description: "",
    rollout_strategy: "global",
    rollout_percentage: "100",
  });
  const [maintenanceForm, setMaintenanceForm] = useState({
    name: "",
    description: "",
    maintenance_type: "scheduled",
    scheduled_start: "",
    scheduled_end: "",
    affected_services: "",
  });
  const [roleForm, setRoleForm] = useState({
    name: "",
    display_name: "",
    role_type: "read_only_auditor",
    description: "",
    permissions: "",
  });
  const [assignmentUserId, setAssignmentUserId] = useState("");
  const [assignmentRoleId, setAssignmentRoleId] = useState("");
  const [assignmentRows, setAssignmentRows] = useState<Row[]>([]);
  const [assignmentError, setAssignmentError] = useState("");
  const [assignmentBusy, setAssignmentBusy] = useState(false);
  const [configurationForm, setConfigurationForm] = useState({
    key: "",
    value: "{}",
    value_type: "json",
    category: "platform",
    description: "",
  });
  const [securityPolicyForm, setSecurityPolicyForm] = useState({
    name: "",
    policy_type: "mfa",
    description: "",
    enforcement_mode: "enforce",
    rules: "{}",
  });
  const [billingEdit, setBillingEdit] = useState<{
    organizationId: string;
    organizationName: string;
    plan: string;
    billing_cycle: string;
  } | null>(null);
  const [flagEdit, setFlagEdit] = useState<{
    id: string;
    name: string;
    description: string;
    rollout_strategy: string;
    rollout_percentage: string;
  } | null>(null);
  const [maintenanceEdit, setMaintenanceEdit] = useState<{
    id: string;
    name: string;
    scheduled_start: string;
    scheduled_end: string;
    affected_services: string;
  } | null>(null);
  const [roleEdit, setRoleEdit] = useState<{
    id: string;
    display_name: string;
    description: string;
    permissions: string;
  } | null>(null);
  const selected = tabs.find((tab) => tab.id === active)!;

  const load = useCallback(async () => {
    if (active === "support" && !connectionId.trim()) {
      setData(null);
      setError("");
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      if (active === "jobs") {
        const [statistics, failedJobs] = await Promise.all([
          apiClient.get<unknown>("/admin/jobs/statistics"),
          apiClient.get<unknown>("/admin/jobs/failed?limit=100"),
        ]);
        setData({ statistics: statistics.data, failed_jobs: failedJobs.data });
      } else if (active === "billing") {
        const [summary, subscriptions] = await Promise.all([
          apiClient.get<unknown>("/admin/billing/usage/summary?days=30"),
          apiClient.get<unknown>("/admin/billing/subscriptions?limit=100"),
        ]);
        setData({ summary: summary.data, subscriptions: subscriptions.data });
      } else if (active === "analytics") {
        const [platform, modules] = await Promise.all([
          apiClient.get<unknown>("/admin/analytics/platform?days=30"),
          apiClient.get<unknown>("/admin/analytics/module-adoption?days=30"),
        ]);
        setData({ platform: platform.data, modules: modules.data });
      } else {
        const path =
          active === "support"
            ? `/connections/${encodeURIComponent(connectionId.trim())}/support/${supportView === "diagnostic" ? "diagnostic" : `${supportView}?limit=100`}`
            : selected.path;
        const response = await apiClient.get<unknown>(`/admin${path}`);
        setData(response.data);
      }
    } catch (cause) {
      setError(
        errorDetail(
          cause,
          "AdminControl could not load this information. Check the API and try again.",
        ),
      );
      setData(null);
    } finally {
      setLoading(false);
    }
  }, [active, connectionId, selected.path, supportView]);

  useEffect(() => {
    void load();
  }, [load, refreshKey]);

  const rows = useMemo(() => {
    const normalized = asRows(data);
    if (!query.trim()) return normalized;
    const needle = query.toLowerCase();
    return normalized.filter((row) => JSON.stringify(row).toLowerCase().includes(needle));
  }, [data, query]);
  const scalarEntries = useMemo(
    () =>
      data && typeof data === "object" && !Array.isArray(data)
        ? Object.entries(data as Row).filter(
            ([, value]) =>
              value == null ||
              typeof value === "string" ||
              typeof value === "number" ||
              typeof value === "boolean",
          )
        : [],
    [data],
  );
  const overview = active === "overview" && data && typeof data === "object" ? (data as Row) : null;
  const jobStatistics =
    active === "jobs" && data && typeof data === "object"
      ? ((data as Row).statistics as Row | undefined)
      : undefined;
  const billingSummary =
    active === "billing" && data && typeof data === "object"
      ? ((data as Row).summary as Row | undefined)
      : undefined;
  const billingTotals =
    billingSummary && billingSummary.totals && typeof billingSummary.totals === "object"
      ? (billingSummary.totals as Row)
      : undefined;
  const platformAnalytics =
    active === "analytics" && data && typeof data === "object"
      ? ((data as Row).platform as Row | undefined)
      : undefined;
  const moduleAnalyticsData =
    active === "analytics" && data && typeof data === "object"
      ? ((data as Row).modules as Row | undefined)
      : undefined;
  const moduleAnalytics =
    moduleAnalyticsData &&
    moduleAnalyticsData.modules &&
    typeof moduleAnalyticsData.modules === "object"
      ? (moduleAnalyticsData.modules as Row)
      : undefined;
  const columns = useMemo(() => {
    if (active === "audit")
      return [
        "occurred_at",
        "event_type",
        "outcome",
        "actor_type",
        "resource_type",
        "reason_code",
        "correlation_id",
      ];
    if (active === "incidents")
      return [
        "incident_number",
        "title",
        "severity",
        "category",
        "status",
        "detected_at",
        "assigned_to_user_id",
      ];
    if (active === "tenants")
      return ["name", "slug", "status", "country", "member_count", "created_at"];
    if (active === "users")
      return [
        "id",
        "email",
        "account_status",
        "verification_state",
        "last_login_at",
        "created_at",
        "organization_count",
      ];
    if (active === "memberships")
      return ["membership_id", "user_email", "organization_name", "role", "status", "created_at"];
    if (active === "sessions")
      return [
        "user_id",
        "status",
        "mfa_verified",
        "created_at",
        "last_seen_at",
        "idle_expires_at",
        "absolute_expires_at",
      ];
    if (active === "monitoring")
      return Object.keys((data && typeof data === "object" ? data : {}) as Row).slice(0, 7);
    if (active === "roles")
      return ["name", "display_name", "role_type", "is_system", "is_active", "permissions"];
    if (active === "security")
      return ["name", "policy_type", "enforcement_mode", "is_active", "updated_at"];
    if (active === "configuration")
      return [
        "key",
        "category",
        "value_type",
        "is_sensitive",
        "version",
        "is_active",
        "updated_at",
      ];
    if (active === "feature-flags")
      return ["key", "name", "rollout_strategy", "rollout_percentage", "status", "is_active"];
    if (active === "maintenance")
      return [
        "name",
        "maintenance_type",
        "status",
        "scheduled_start",
        "scheduled_end",
        "affected_services",
      ];
    if (active === "jobs")
      return ["job_type", "status", "error_class", "attempt_count", "created_at", "available_at"];
    if (active === "support" && supportView === "sessions")
      return [
        "organization_id",
        "operator_user_id",
        "status",
        "started_at",
        "expires_at",
        "granted_permissions",
      ];
    if (active === "support")
      return [
        "organization_id",
        "status",
        "reason",
        "requested_permissions",
        "requested_at",
        "expires_at",
      ];
    if (active === "billing")
      return [
        "organization_id",
        "name",
        "plan",
        "subscription_status",
        "billing_cycle",
        "current_period_end",
        "cancel_at_period_end",
      ];
    return rows[0] ? Object.keys(rows[0]).slice(0, 7) : [];
  }, [active, data, rows, supportView]);

  function beginAction(kind: string, row: Row, operation: string, label: string) {
    const id = String(
      row.id ?? row.membership_id ?? row.organization_id ?? row.user_id ?? row.incident_id ?? "",
    );
    if (!id) return;
    const subject = String(
      row.name ??
        row.email ??
        row.title ??
        row.incident_number ??
        row.job_type ??
        row.key ??
        row.reason ??
        id,
    );
    setPendingAction({
      kind,
      id,
      operation,
      label,
      subject,
      organizationId: row.organization_id == null ? undefined : String(row.organization_id),
    });
    setReason("");
    setActionError("");
  }

  function actionNeedsReason(action: PendingAction): boolean {
    return [
      "tenant:suspend",
      "tenant:reactivate",
      "tenant:close",
      "user:suspend",
      "user:reactivate",
      "user:close",
      "user:revoke-sessions",
      "incident:resolve",
      "job:cancel",
      "maintenance:cancel",
      "support:deny",
      "support:revoke",
      "support-session:end",
      "support-session:revoke",
      "role-assignment:revoke",
      "admin-session:revoke",
      "billing:cancel",
    ].includes(`${action.kind}:${action.operation}`);
  }

  async function applyAction() {
    if (!pendingAction || (actionNeedsReason(pendingAction) && !reason.trim())) return;
    setActionBusy(true);
    setActionError("");
    const id = encodeURIComponent(pendingAction.id);
    const why = reason.trim();
    try {
      if (pendingAction.kind === "tenant") {
        if (pendingAction.operation === "close")
          await apiClient.post(`/admin/tenants/${id}/close`, { reason: why, archive: true });
        else
          await apiClient.post(`/admin/tenants/${id}/${pendingAction.operation}`, { reason: why });
      } else if (pendingAction.kind === "user") {
        if (pendingAction.operation === "revoke-sessions")
          await apiClient.post(`/admin/users/${id}/sessions/revoke-all`, { reason: why });
        else await apiClient.post(`/admin/users/${id}/${pendingAction.operation}`, { reason: why });
      } else if (pendingAction.kind === "membership" && pendingAction.organizationId) {
        await apiClient.post(
          `/admin/connections/${encodeURIComponent(pendingAction.organizationId)}/accounts/${id}/revoke`,
        );
      } else if (pendingAction.kind === "incident") {
        if (pendingAction.operation === "resolve")
          await apiClient.post(`/admin/incidents/${id}/resolve`, { resolution_summary: why });
        else await apiClient.post(`/admin/incidents/${id}/close`);
      } else if (pendingAction.kind === "job") {
        const suffix =
          pendingAction.operation === "cancel"
            ? `/cancel?reason=${encodeURIComponent(why)}`
            : "/retry";
        await apiClient.post(`/admin/jobs/${id}${suffix}`);
      } else if (pendingAction.kind === "flag") {
        if (pendingAction.operation === "archive")
          await apiClient.delete(`/admin/feature-flags/${id}`);
        else await apiClient.post(`/admin/feature-flags/${id}/${pendingAction.operation}`);
      } else if (pendingAction.kind === "configuration") {
        await apiClient.delete(`/admin/configurations/${id}`);
      } else if (pendingAction.kind === "security-policy") {
        if (pendingAction.operation === "archive")
          await apiClient.delete(`/admin/security/policies/${id}`);
        else
          await apiClient.patch(`/admin/security/policies/${id}`, {
            is_active: pendingAction.operation === "activate",
          });
      } else if (pendingAction.kind === "maintenance") {
        await apiClient.post(`/admin/maintenance-windows/${id}/cancel`, { reason: why });
      } else if (pendingAction.kind === "support") {
        const base = `/admin/connections/${encodeURIComponent(connectionId.trim())}/support/requests/${id}`;
        if (pendingAction.operation === "approve") await apiClient.post(`${base}/approve`, {});
        else await apiClient.post(`${base}/${pendingAction.operation}`, { reason: why });
      } else if (pendingAction.kind === "support-session") {
        const base = `/admin/connections/${encodeURIComponent(connectionId.trim())}/support`;
        if (pendingAction.operation === "session")
          await apiClient.post(`${base}/requests/${id}/session`);
        else
          await apiClient.post(`${base}/sessions/${id}/${pendingAction.operation}`, {
            reason: why,
          });
      } else if (pendingAction.kind === "role") {
        await apiClient.patch(`/admin/roles/${id}`, {
          is_active: pendingAction.operation === "activate",
        });
      } else if (pendingAction.kind === "role-assignment" && pendingAction.userId) {
        await apiClient.delete(
          `/admin/users/${encodeURIComponent(pendingAction.userId)}/roles/${id}`,
          { data: { reason: why } },
        );
      } else if (pendingAction.kind === "admin-session") {
        await apiClient.post(`/admin/admin-sessions/${id}/revoke`, { reason: why });
      } else if (pendingAction.kind === "billing" && pendingAction.organizationId) {
        await apiClient.post(
          `/admin/connections/${encodeURIComponent(pendingAction.organizationId)}/billing/subscription/cancel`,
          { reason: why, immediate: false },
        );
      }
      if (pendingAction.kind === "role-assignment")
        setAssignmentRows((current) =>
          current.filter((assignment) => String(assignment.role_id) !== pendingAction.id),
        );
      setPendingAction(null);
      setReason("");
      setRefreshKey((value) => value + 1);
    } catch (cause) {
      setActionError(
        errorDetail(
          cause,
          "The change was rejected. Check the record state and your platform role.",
        ),
      );
    } finally {
      setActionBusy(false);
    }
  }

  async function createRecord(path: string, payload: Row, reset: () => void) {
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.post(`/admin${path}`, payload);
      reset();
      setRefreshKey((value) => value + 1);
    } catch (cause) {
      setFormError(
        errorDetail(
          cause,
          "The record could not be created. Check the fields and your platform role.",
        ),
      );
    } finally {
      setFormBusy(false);
    }
  }

  async function saveConfiguration() {
    if (!configEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      const value = JSON.parse(configEdit.value) as unknown;
      if (value !== null && (typeof value !== "object" || Array.isArray(value)))
        throw new Error("Configuration value must be a JSON object or null.");
      await apiClient.patch(`/admin/configurations/${encodeURIComponent(configEdit.key)}`, {
        value,
        change_reason: configEdit.changeReason.trim() || undefined,
      });
      setConfigEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(
        cause instanceof Error && !("response" in cause)
          ? cause.message
          : errorDetail(cause, "The configuration could not be updated."),
      );
    } finally {
      setFormBusy(false);
    }
  }

  async function saveTenant() {
    if (!tenantEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(`/admin/tenants/${encodeURIComponent(tenantEdit.id)}`, {
        name: tenantEdit.name.trim() || undefined,
        country: tenantEdit.country.trim().toUpperCase() || undefined,
        timezone: tenantEdit.timezone.trim() || undefined,
        default_currency: tenantEdit.default_currency.trim().toUpperCase() || undefined,
      });
      setTenantEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "Organization settings could not be saved."));
    } finally {
      setFormBusy(false);
    }
  }

  async function saveIncidentAssignment() {
    if (!incidentEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(`/admin/incidents/${encodeURIComponent(incidentEdit.id)}`, {
        assigned_to_user_id: incidentEdit.assigned_to_user_id.trim() || null,
      });
      setIncidentEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "Incident assignment could not be saved."));
    } finally {
      setFormBusy(false);
    }
  }

  async function saveBillingEdit() {
    if (!billingEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(
        `/admin/connections/${encodeURIComponent(billingEdit.organizationId)}/billing/subscription`,
        {
          plan: billingEdit.plan.trim() || undefined,
          billing_cycle: billingEdit.billing_cycle || undefined,
        },
      );
      setBillingEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "The subscription could not be updated."));
    } finally {
      setFormBusy(false);
    }
  }

  async function saveFeatureFlag() {
    if (!flagEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(`/admin/feature-flags/${encodeURIComponent(flagEdit.id)}`, {
        name: flagEdit.name.trim(),
        description: flagEdit.description.trim() || null,
        rollout_strategy: flagEdit.rollout_strategy,
        rollout_percentage:
          flagEdit.rollout_strategy === "percentage" ? Number(flagEdit.rollout_percentage) : null,
      });
      setFlagEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "The feature flag could not be updated."));
    } finally {
      setFormBusy(false);
    }
  }

  async function saveMaintenance() {
    if (!maintenanceEdit) return;
    const start = new Date(maintenanceEdit.scheduled_start);
    const end = new Date(maintenanceEdit.scheduled_end);
    if (
      end <= start ||
      !maintenanceEdit.affected_services.split(",").some((service) => service.trim())
    ) {
      setFormError(
        end <= start
          ? "The maintenance end time must be after the start time."
          : "Enter at least one affected service.",
      );
      return;
    }
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(
        `/admin/maintenance-windows/${encodeURIComponent(maintenanceEdit.id)}`,
        {
          scheduled_start: start.toISOString(),
          scheduled_end: end.toISOString(),
          affected_services: maintenanceEdit.affected_services
            .split(",")
            .map((service) => service.trim())
            .filter(Boolean),
        },
      );
      setMaintenanceEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "The maintenance window could not be updated."));
    } finally {
      setFormBusy(false);
    }
  }

  async function saveRole() {
    if (!roleEdit) return;
    setFormBusy(true);
    setFormError("");
    try {
      await apiClient.patch(`/admin/roles/${encodeURIComponent(roleEdit.id)}`, {
        display_name: roleEdit.display_name.trim(),
        description: roleEdit.description.trim() || null,
        permissions: roleEdit.permissions
          .split(",")
          .map((permission) => permission.trim())
          .filter(Boolean),
      });
      setRoleEdit(null);
      setRefreshKey((current) => current + 1);
    } catch (cause) {
      setFormError(errorDetail(cause, "The platform role could not be updated."));
    } finally {
      setFormBusy(false);
    }
  }

  async function loadRoleAssignments() {
    if (!assignmentUserId.trim()) return;
    setAssignmentBusy(true);
    setAssignmentError("");
    try {
      const response = await apiClient.get<unknown>(
        `/admin/users/${encodeURIComponent(assignmentUserId.trim())}/roles`,
      );
      setAssignmentRows(asRows(response.data));
    } catch (cause) {
      setAssignmentRows([]);
      setAssignmentError(
        errorDetail(cause, "Could not load this user's platform role assignments."),
      );
    } finally {
      setAssignmentBusy(false);
    }
  }

  async function assignPlatformRole(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!assignmentUserId.trim() || !assignmentRoleId) return;
    setAssignmentBusy(true);
    setAssignmentError("");
    try {
      await apiClient.post(`/admin/users/${encodeURIComponent(assignmentUserId.trim())}/roles`, {
        user_id: assignmentUserId.trim(),
        role_id: assignmentRoleId,
      });
      await loadRoleAssignments();
    } catch (cause) {
      setAssignmentError(errorDetail(cause, "Could not assign this platform role."));
    } finally {
      setAssignmentBusy(false);
    }
  }

  function rowActions(row: Row) {
    if (active === "tenants") {
      const suspended = String(row.status).toLowerCase() === "suspended";
      const closed = String(row.status).toLowerCase() === "closed";
      return (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={buttonClass}
            disabled={closed}
            onClick={() =>
              beginAction(
                "tenant",
                row,
                suspended ? "reactivate" : "suspend",
                suspended ? "Reactivate organization" : "Suspend organization",
              )
            }
          >
            {suspended ? "Reactivate" : "Suspend"}
          </button>
          <button
            type="button"
            className={buttonClass}
            disabled={closed}
            onClick={() => {
              setFormError("");
              setTenantEdit({
                id: String(row.id),
                name: String(row.name ?? ""),
                country: String(row.country ?? ""),
                timezone: String(row.timezone ?? ""),
                default_currency: String(row.default_currency ?? ""),
              });
            }}
          >
            Edit details
          </button>
          {!closed && (
            <button
              type="button"
              className={`${buttonClass} border-red-300 text-red-700`}
              onClick={() => beginAction("tenant", row, "close", "Close organization")}
            >
              Close
            </button>
          )}
        </div>
      );
    }
    if (active === "users") {
      const status = String(row.account_status ?? row.status).toLowerCase();
      return (
        <div className="flex flex-wrap gap-2">
          {status === "suspended" ? (
            <button
              type="button"
              className={buttonClass}
              onClick={() => beginAction("user", row, "reactivate", "Reactivate account")}
            >
              Reactivate
            </button>
          ) : (
            <button
              type="button"
              className={buttonClass}
              onClick={() => beginAction("user", row, "suspend", "Suspend account")}
            >
              Suspend
            </button>
          )}
          <button
            type="button"
            className={buttonClass}
            onClick={() => beginAction("user", row, "revoke-sessions", "Revoke all user sessions")}
          >
            Revoke sessions
          </button>
          {status !== "closed" && (
            <button
              type="button"
              className={`${buttonClass} border-red-300 text-red-700`}
              onClick={() => beginAction("user", row, "close", "Close user account")}
            >
              Close account
            </button>
          )}
        </div>
      );
    }
    if (active === "memberships")
      return (
        <button
          type="button"
          className={`${buttonClass} border-red-300 text-red-700`}
          onClick={() => beginAction("membership", row, "revoke", "Revoke organization membership")}
        >
          Revoke access
        </button>
      );
    if (active === "sessions")
      return (
        <button
          type="button"
          className={`${buttonClass} border-red-300 text-red-700`}
          onClick={() => beginAction("admin-session", row, "revoke", "Revoke admin session")}
        >
          Revoke session
        </button>
      );
    if (active === "incidents") {
      const status = String(row.status).toLowerCase();
      const assign = (
        <button
          type="button"
          className={buttonClass}
          onClick={() => {
            setFormError("");
            setIncidentEdit({
              id: String(row.id ?? ""),
              title: String(row.title ?? row.incident_number ?? "incident"),
              assigned_to_user_id: String(row.assigned_to_user_id ?? ""),
            });
          }}
        >
          Assign
        </button>
      );
      if (status === "resolved")
        return (
          <div className="flex gap-2">
            <button
              type="button"
              className={buttonClass}
              onClick={() => beginAction("incident", row, "close", "Close resolved incident")}
            >
              Close incident
            </button>
            {assign}
          </div>
        );
      if (status !== "closed")
        return (
          <div className="flex gap-2">
            <button
              type="button"
              className={buttonClass}
              onClick={() => beginAction("incident", row, "resolve", "Resolve incident")}
            >
              Resolve
            </button>
            {assign}
          </div>
        );
    }
    if (active === "jobs")
      return (
        <button
          type="button"
          className={buttonClass}
          onClick={() => beginAction("job", row, "retry", "Retry failed job")}
        >
          Retry
        </button>
      );
    if (active === "feature-flags") {
      const enabled = row.is_active === true || String(row.status).toLowerCase() === "active";
      return (
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() =>
              beginAction(
                "flag",
                row,
                enabled ? "deactivate" : "activate",
                enabled ? "Deactivate feature flag" : "Activate feature flag",
              )
            }
          >
            {enabled ? "Deactivate" : "Activate"}
          </button>
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setFormError("");
              setFlagEdit({
                id: String(row.id ?? ""),
                name: String(row.name ?? ""),
                description: String(row.description ?? ""),
                rollout_strategy: String(row.rollout_strategy ?? "global"),
                rollout_percentage: String(row.rollout_percentage ?? 0),
              });
            }}
          >
            Edit rollout
          </button>
          <button
            type="button"
            className={`${buttonClass} border-red-300 text-red-700`}
            onClick={() => beginAction("flag", row, "archive", "Archive feature flag")}
          >
            Archive
          </button>
        </div>
      );
    }
    if (
      active === "maintenance" &&
      ["scheduled", "in_progress"].includes(String(row.status).toLowerCase())
    )
      return (
        <div className="flex gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setFormError("");
              setMaintenanceEdit({
                id: String(row.id ?? ""),
                name: String(row.name ?? "maintenance"),
                scheduled_start: toLocalInput(row.scheduled_start),
                scheduled_end: toLocalInput(row.scheduled_end),
                affected_services: Array.isArray(row.affected_services)
                  ? row.affected_services.join(", ")
                  : "",
              });
            }}
          >
            Edit
          </button>
          <button
            type="button"
            className={buttonClass}
            onClick={() => beginAction("maintenance", row, "cancel", "Cancel maintenance window")}
          >
            Cancel
          </button>
        </div>
      );
    if (active === "support") {
      if (supportView === "sessions") {
        const status = String(row.status).toLowerCase();
        if (["active", "open", "in_progress"].includes(status))
          return (
            <div className="flex gap-2">
              <button
                type="button"
                className={buttonClass}
                onClick={() => beginAction("support-session", row, "end", "End support session")}
              >
                End session
              </button>
              <button
                type="button"
                className={`${buttonClass} border-red-300 text-red-700`}
                onClick={() =>
                  beginAction("support-session", row, "revoke", "Revoke support session")
                }
              >
                Revoke
              </button>
            </div>
          );
        return null;
      }
      if (supportView === "diagnostic") return null;
      const status = String(row.status).toLowerCase();
      if (status === "pending")
        return (
          <div className="flex gap-2">
            <button
              type="button"
              className={buttonClass}
              onClick={() => beginAction("support", row, "approve", "Approve support access")}
            >
              Approve
            </button>
            <button
              type="button"
              className={`${buttonClass} border-red-300 text-red-700`}
              onClick={() => beginAction("support", row, "deny", "Deny support request")}
            >
              Deny
            </button>
          </div>
        );
      if (status === "approved")
        return (
          <div className="flex gap-2">
            <button
              type="button"
              className={buttonClass}
              onClick={() =>
                beginAction("support-session", row, "session", "Start approved support session")
              }
            >
              Start session
            </button>
            <button
              type="button"
              className={`${buttonClass} border-red-300 text-red-700`}
              onClick={() => beginAction("support", row, "revoke", "Revoke support access")}
            >
              Revoke
            </button>
          </div>
        );
    }
    if (active === "roles" && row.is_system !== true) {
      const enabled = row.is_active === true;
      return (
        <div className="flex gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setFormError("");
              setRoleEdit({
                id: String(row.id ?? ""),
                display_name: String(row.display_name ?? row.name ?? ""),
                description: String(row.description ?? ""),
                permissions: Array.isArray(row.permissions) ? row.permissions.join(", ") : "",
              });
            }}
          >
            Edit
          </button>
          <button
            type="button"
            className={buttonClass}
            onClick={() =>
              beginAction(
                "role",
                row,
                enabled ? "deactivate" : "activate",
                enabled ? "Deactivate platform role" : "Activate platform role",
              )
            }
          >
            {enabled ? "Deactivate" : "Activate"}
          </button>
        </div>
      );
    }
    if (active === "security") {
      const enabled = row.is_active === true;
      return (
        <div className="flex gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() =>
              beginAction(
                "security-policy",
                row,
                enabled ? "deactivate" : "activate",
                enabled ? "Disable security policy" : "Enable security policy",
              )
            }
          >
            {enabled ? "Disable" : "Enable"}
          </button>
          <button
            type="button"
            className={`${buttonClass} border-red-300 text-red-700`}
            onClick={() => beginAction("security-policy", row, "archive", "Delete security policy")}
          >
            Delete
          </button>
        </div>
      );
    }
    if (active === "billing") {
      const status = String(row.subscription_status).toLowerCase();
      return (
        <div className="flex gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setFormError("");
              setBillingEdit({
                organizationId: String(row.organization_id ?? ""),
                organizationName: String(row.name ?? "organization"),
                plan: String(row.plan ?? ""),
                billing_cycle: String(row.billing_cycle ?? "month"),
              });
            }}
          >
            Change plan
          </button>
          {!["cancelled", "expired"].includes(status) && (
            <button
              type="button"
              className={`${buttonClass} border-red-300 text-red-700`}
              onClick={() => beginAction("billing", row, "cancel", "Cancel subscription")}
            >
              Cancel subscription
            </button>
          )}
        </div>
      );
    }
    if (active === "configuration") {
      const key = String(row.key ?? "");
      return (
        <div className="flex gap-2">
          <button
            type="button"
            className={buttonClass}
            onClick={() => {
              setFormError("");
              setConfigEdit({
                key,
                value: JSON.stringify(row.value ?? null, null, 2),
                changeReason: "",
              });
            }}
          >
            Edit value
          </button>
          <button
            type="button"
            className={`${buttonClass} border-red-300 text-red-700`}
            onClick={() => beginAction("configuration", row, "archive", "Archive configuration")}
          >
            Archive
          </button>
        </div>
      );
    }
    return null;
  }

  return (
    <main className="mx-auto w-full max-w-[1440px] px-5 py-8 sm:px-8">
      <div className="mb-7 flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-[var(--color-text-muted)]">
            Platform staff
          </p>
          <h1 className="text-3xl font-bold tracking-tight text-[var(--color-text)]">
            AdminControl
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-[var(--color-text-secondary)]">
            Platform operations, access governance, security response and audit. Every change is
            checked by server authorization and recorded where the API provides audit events.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setRefreshKey((value) => value + 1)}
          className={buttonClass}
        >
          Refresh data
        </button>
      </div>

      <div className="grid gap-6 xl:grid-cols-[230px_minmax(0,1fr)]">
        <nav
          aria-label="AdminControl sections"
          className="flex gap-2 overflow-x-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-2 xl:block xl:space-y-1 xl:self-start"
        >
          {tabs.map((tab) => (
            <button
              key={tab.id}
              type="button"
              aria-current={active === tab.id ? "page" : undefined}
              onClick={() => {
                setActive(tab.id);
                setQuery("");
                setFormError("");
                setConfigEdit(null);
                setTenantEdit(null);
                setIncidentEdit(null);
                setBillingEdit(null);
                setFlagEdit(null);
                setMaintenanceEdit(null);
                setRoleEdit(null);
                setPendingAction(null);
                setActionError("");
              }}
              className={`block shrink-0 rounded-lg px-3 py-2 text-left text-sm font-medium xl:w-full ${active === tab.id ? "bg-[var(--color-action)] text-[var(--color-action-text)]" : "text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)]"}`}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <section className="min-w-0">
          <div className="mb-5">
            <h2 className="text-xl font-semibold text-[var(--color-text)]">{selected.label}</h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              {selected.description}
            </p>
          </div>

          {error && (
            <div
              role="alert"
              className="mb-5 rounded-xl border border-red-300 bg-red-50 p-4 text-sm text-red-900"
            >
              <strong className="block">Could not load this section</strong>
              <span className="mt-1 block">{error}</span>
            </div>
          )}
          {loading && (
            <div
              role="status"
              className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-8 text-sm text-[var(--color-text-secondary)]"
            >
              Loading platform data…
            </div>
          )}

          {active === "support" && !loading && (
            <div className="mb-4 max-w-lg">
              <label className="block text-sm font-medium text-[var(--color-text-secondary)]">
                Organization ID
                <input
                  value={connectionInput}
                  onChange={(event) => setConnectionInput(event.target.value)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter") setConnectionId(connectionInput.trim());
                  }}
                  placeholder="Enter organization ID to review support access"
                  className={inputClass}
                />
              </label>
              <p className="mt-1 text-xs text-[var(--color-text-muted)]">
                The support API scopes requests, sessions and diagnostics to an organization.
              </p>
              <button
                type="button"
                onClick={() => setConnectionId(connectionInput.trim())}
                disabled={!connectionInput.trim()}
                className={`${buttonClass} mt-2`}
              >
                Load organization
              </button>
              {connectionId && (
                <div className="mt-3 flex flex-wrap gap-2">
                  {(["requests", "sessions", "diagnostic"] as const).map((view) => (
                    <button
                      key={view}
                      type="button"
                      aria-pressed={supportView === view}
                      onClick={() => setSupportView(view)}
                      className={`${buttonClass} ${supportView === view ? "bg-[var(--color-action)] text-[var(--color-action-text)]" : ""}`}
                    >
                      {displayKey(view)}
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          {active === "support" && supportView === "requests" && connectionId && !loading && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                void createRecord(
                  `/connections/${encodeURIComponent(connectionId.trim())}/support/requests`,
                  {
                    reason: supportRequestForm.reason,
                    requested_permissions: supportRequestForm.requested_permissions
                      .split(",")
                      .map((permission) => permission.trim())
                      .filter(Boolean),
                  },
                  () =>
                    setSupportRequestForm({ reason: "", requested_permissions: "documents.read" }),
                );
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Request support access
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Reason
                <input
                  required
                  maxLength={512}
                  value={supportRequestForm.reason}
                  onChange={(event) =>
                    setSupportRequestForm({ ...supportRequestForm, reason: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Requested permissions, comma separated
                <input
                  required
                  value={supportRequestForm.requested_permissions}
                  onChange={(event) =>
                    setSupportRequestForm({
                      ...supportRequestForm,
                      requested_permissions: event.target.value,
                    })
                  }
                  placeholder="documents.read,organization.read"
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Submitting…" : "Submit support request"}
              </button>
            </form>
          )}

          {!loading && overview && (
            <div className="grid gap-3 sm:grid-cols-2 2xl:grid-cols-4">
              {Object.entries(overview)
                .filter(
                  ([key, value]) =>
                    key in metricLabels && (typeof value === "string" || typeof value === "number"),
                )
                .map(([key, value]) => (
                  <article
                    key={key}
                    className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
                  >
                    <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                      {metricLabels[key]}
                    </p>
                    <p className="mt-3 text-2xl font-bold text-[var(--color-text)]">
                      {readable(value)}
                    </p>
                  </article>
                ))}
            </div>
          )}

          {!loading && active === "jobs" && jobStatistics && (
            <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(jobStatistics)
                .filter(
                  ([, value]) =>
                    value == null ||
                    typeof value === "string" ||
                    typeof value === "number" ||
                    typeof value === "boolean",
                )
                .map(([key, value]) => (
                  <article
                    key={key}
                    className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                      {displayKey(key)}
                    </p>
                    <p className="mt-2 text-xl font-bold text-[var(--color-text)]">
                      {readable(value)}
                    </p>
                  </article>
                ))}
            </div>
          )}
          {!loading && active === "billing" && billingSummary && (
            <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {Object.entries(billingSummary)
                .filter(
                  ([key, value]) =>
                    key !== "totals" && (typeof value === "string" || typeof value === "number"),
                )
                .map(([key, value]) => (
                  <article
                    key={key}
                    className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                      {displayKey(key)}
                    </p>
                    <p className="mt-2 text-xl font-bold text-[var(--color-text)]">
                      {readable(value)}
                    </p>
                  </article>
                ))}
              {billingTotals &&
                Object.entries(billingTotals).map(([key, value]) => (
                  <article
                    key={key}
                    className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                      {displayKey(key)}
                    </p>
                    <p className="mt-2 text-xl font-bold text-[var(--color-text)]">
                      {readable(value)}
                    </p>
                  </article>
                ))}
            </div>
          )}

          {!loading && active === "incidents" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                void createRecord("/incidents", incidentForm, () =>
                  setIncidentForm({
                    title: "",
                    description: "",
                    severity: "medium",
                    category: "infrastructure",
                  }),
                );
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Create incident
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Title
                <input
                  required
                  maxLength={255}
                  value={incidentForm.title}
                  onChange={(event) =>
                    setIncidentForm({ ...incidentForm, title: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Severity
                <select
                  value={incidentForm.severity}
                  onChange={(event) =>
                    setIncidentForm({ ...incidentForm, severity: event.target.value })
                  }
                  className={inputClass}
                >
                  {["info", "low", "medium", "high", "critical"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Category
                <select
                  value={incidentForm.category}
                  onChange={(event) =>
                    setIncidentForm({ ...incidentForm, category: event.target.value })
                  }
                  className={inputClass}
                >
                  {[
                    "authentication",
                    "authorization",
                    "data_exposure",
                    "infrastructure",
                    "provider",
                    "data_integrity",
                    "compliance",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <textarea
                  required
                  maxLength={2048}
                  rows={2}
                  value={incidentForm.description}
                  onChange={(event) =>
                    setIncidentForm({ ...incidentForm, description: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Creating…" : "Create incident"}
              </button>
            </form>
          )}

          {!loading && active === "security" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                try {
                  const rules = JSON.parse(securityPolicyForm.rules) as unknown;
                  if (rules === null || typeof rules !== "object" || Array.isArray(rules))
                    throw new Error("Rules must be a JSON object.");
                  void createRecord("/security/policies", { ...securityPolicyForm, rules }, () =>
                    setSecurityPolicyForm({
                      name: "",
                      policy_type: "mfa",
                      description: "",
                      enforcement_mode: "enforce",
                      rules: "{}",
                    }),
                  );
                } catch (cause) {
                  setFormError(cause instanceof Error ? cause.message : "Invalid policy rules.");
                }
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Create security policy
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Name
                <input
                  required
                  value={securityPolicyForm.name}
                  onChange={(event) =>
                    setSecurityPolicyForm({ ...securityPolicyForm, name: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Policy type
                <select
                  value={securityPolicyForm.policy_type}
                  onChange={(event) =>
                    setSecurityPolicyForm({
                      ...securityPolicyForm,
                      policy_type: event.target.value,
                    })
                  }
                  className={inputClass}
                >
                  {[
                    "mfa",
                    "session",
                    "password",
                    "api_access",
                    "tenant_isolation",
                    "data_retention",
                    "export_control",
                    "privileged_access",
                    "support_access",
                    "export_authorization",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Enforcement
                <select
                  value={securityPolicyForm.enforcement_mode}
                  onChange={(event) =>
                    setSecurityPolicyForm({
                      ...securityPolicyForm,
                      enforcement_mode: event.target.value,
                    })
                  }
                  className={inputClass}
                >
                  {["monitor", "warn", "enforce", "block"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Rules (JSON object)
                <textarea
                  required
                  rows={3}
                  value={securityPolicyForm.rules}
                  onChange={(event) =>
                    setSecurityPolicyForm({ ...securityPolicyForm, rules: event.target.value })
                  }
                  className={`${inputClass} font-mono`}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <input
                  value={securityPolicyForm.description}
                  onChange={(event) =>
                    setSecurityPolicyForm({
                      ...securityPolicyForm,
                      description: event.target.value,
                    })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Creating…" : "Create policy"}
              </button>
            </form>
          )}

          {!loading && active === "feature-flags" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                void createRecord(
                  "/feature-flags",
                  { ...flagForm, rollout_percentage: Number(flagForm.rollout_percentage) },
                  () =>
                    setFlagForm({
                      key: "",
                      name: "",
                      description: "",
                      rollout_strategy: "global",
                      rollout_percentage: "100",
                    }),
                );
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Create feature flag
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Key
                <input
                  required
                  pattern="[A-Za-z][A-Za-z0-9_-]*"
                  value={flagForm.key}
                  onChange={(event) => setFlagForm({ ...flagForm, key: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Name
                <input
                  required
                  value={flagForm.name}
                  onChange={(event) => setFlagForm({ ...flagForm, name: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Rollout strategy
                <select
                  value={flagForm.rollout_strategy}
                  onChange={(event) =>
                    setFlagForm({ ...flagForm, rollout_strategy: event.target.value })
                  }
                  className={inputClass}
                >
                  {["global", "tenant", "role", "percentage", "scheduled"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Rollout percentage
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={flagForm.rollout_percentage}
                  onChange={(event) =>
                    setFlagForm({ ...flagForm, rollout_percentage: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <input
                  value={flagForm.description}
                  onChange={(event) =>
                    setFlagForm({ ...flagForm, description: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Creating…" : "Create flag"}
              </button>
            </form>
          )}

          {!loading && active === "maintenance" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                const start = new Date(maintenanceForm.scheduled_start);
                const end = new Date(maintenanceForm.scheduled_end);
                if (end <= start) {
                  setFormError("The maintenance end time must be after the start time.");
                  return;
                }
                void createRecord(
                  "/maintenance-windows",
                  {
                    ...maintenanceForm,
                    scheduled_start: start.toISOString(),
                    scheduled_end: end.toISOString(),
                    affected_services: maintenanceForm.affected_services
                      .split(",")
                      .map((service) => service.trim())
                      .filter(Boolean),
                  },
                  () =>
                    setMaintenanceForm({
                      name: "",
                      description: "",
                      maintenance_type: "scheduled",
                      scheduled_start: "",
                      scheduled_end: "",
                      affected_services: "",
                    }),
                );
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Schedule maintenance
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Name
                <input
                  required
                  value={maintenanceForm.name}
                  onChange={(event) =>
                    setMaintenanceForm({ ...maintenanceForm, name: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Type
                <select
                  value={maintenanceForm.maintenance_type}
                  onChange={(event) =>
                    setMaintenanceForm({ ...maintenanceForm, maintenance_type: event.target.value })
                  }
                  className={inputClass}
                >
                  {["scheduled", "emergency", "planned", "rolling"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Start time
                <input
                  required
                  type="datetime-local"
                  value={maintenanceForm.scheduled_start}
                  onChange={(event) =>
                    setMaintenanceForm({ ...maintenanceForm, scheduled_start: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                End time
                <input
                  required
                  type="datetime-local"
                  value={maintenanceForm.scheduled_end}
                  onChange={(event) =>
                    setMaintenanceForm({ ...maintenanceForm, scheduled_end: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Affected services, comma separated
                <input
                  required
                  value={maintenanceForm.affected_services}
                  onChange={(event) =>
                    setMaintenanceForm({
                      ...maintenanceForm,
                      affected_services: event.target.value,
                    })
                  }
                  placeholder="api, web"
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <input
                  value={maintenanceForm.description}
                  onChange={(event) =>
                    setMaintenanceForm({ ...maintenanceForm, description: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Scheduling…" : "Schedule maintenance"}
              </button>
            </form>
          )}

          {!loading && active === "roles" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                void createRecord(
                  "/roles",
                  {
                    ...roleForm,
                    permissions: roleForm.permissions
                      .split(",")
                      .map((permission) => permission.trim())
                      .filter(Boolean),
                  },
                  () =>
                    setRoleForm({
                      name: "",
                      display_name: "",
                      role_type: "read_only_auditor",
                      description: "",
                      permissions: "",
                    }),
                );
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Create platform role
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Role key
                <input
                  required
                  pattern="[A-Za-z][A-Za-z0-9_-]+"
                  value={roleForm.name}
                  onChange={(event) => setRoleForm({ ...roleForm, name: event.target.value })}
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Display name
                <input
                  required
                  value={roleForm.display_name}
                  onChange={(event) =>
                    setRoleForm({ ...roleForm, display_name: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Role type
                <select
                  value={roleForm.role_type}
                  onChange={(event) => setRoleForm({ ...roleForm, role_type: event.target.value })}
                  className={inputClass}
                >
                  {[
                    "super_admin",
                    "platform_admin",
                    "security_admin",
                    "operations_admin",
                    "support_operator",
                    "billing_admin",
                    "read_only_auditor",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Permissions, comma separated
                <input
                  required
                  value={roleForm.permissions}
                  onChange={(event) =>
                    setRoleForm({ ...roleForm, permissions: event.target.value })
                  }
                  placeholder="tenant.read, user.read"
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <input
                  value={roleForm.description}
                  onChange={(event) =>
                    setRoleForm({ ...roleForm, description: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Creating…" : "Create role"}
              </button>
            </form>
          )}

          {!loading && active === "roles" && (
            <section className="mb-5 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
              <h3 className="font-semibold text-[var(--color-text)]">Platform user assignments</h3>
              <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                Load a user’s current grants, assign one of the listed roles, or revoke an existing
                grant.
              </p>
              <div className="mt-3 flex flex-wrap items-end gap-3">
                <label className="min-w-64 flex-1 text-sm text-[var(--color-text-secondary)]">
                  User ID
                  <input
                    value={assignmentUserId}
                    onChange={(event) => setAssignmentUserId(event.target.value)}
                    className={inputClass}
                  />
                </label>
                <button
                  type="button"
                  disabled={!assignmentUserId.trim() || assignmentBusy}
                  onClick={() => void loadRoleAssignments()}
                  className={buttonClass}
                >
                  {assignmentBusy ? "Loading…" : "Load assignments"}
                </button>
              </div>
              <form
                className="mt-3 flex flex-wrap items-end gap-3"
                onSubmit={(event) => void assignPlatformRole(event)}
              >
                <label className="min-w-64 flex-1 text-sm text-[var(--color-text-secondary)]">
                  Platform role
                  <select
                    required
                    value={assignmentRoleId}
                    onChange={(event) => setAssignmentRoleId(event.target.value)}
                    className={inputClass}
                  >
                    <option value="">Select a role</option>
                    {rows.map((role) => (
                      <option
                        key={String(role.id)}
                        value={String(role.id)}
                        disabled={role.is_active === false}
                      >
                        {String(role.display_name ?? role.name)}
                        {role.is_active === false ? " (inactive)" : ""}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="submit"
                  disabled={!assignmentUserId.trim() || !assignmentRoleId || assignmentBusy}
                  className={buttonClass}
                >
                  {assignmentBusy ? "Saving…" : "Assign role"}
                </button>
              </form>
              {assignmentError && (
                <p role="alert" className="mt-3 text-sm text-red-700">
                  {assignmentError}
                </p>
              )}
              {assignmentRows.length > 0 && (
                <div className="mt-4 overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs uppercase text-[var(--color-text-muted)]">
                      <tr>
                        <th className="py-2 pr-4">Role</th>
                        <th className="py-2 pr-4">Type</th>
                        <th className="py-2 pr-4">Status</th>
                        <th className="py-2 pr-4">Expires</th>
                        <th className="py-2">Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {assignmentRows.map((assignment) => (
                        <tr
                          key={String(assignment.id)}
                          className="border-t border-[var(--color-border)]"
                        >
                          <td className="py-2 pr-4">{readable(assignment.role_name)}</td>
                          <td className="py-2 pr-4">{readable(assignment.role_type)}</td>
                          <td className="py-2 pr-4">{readable(assignment.status)}</td>
                          <td className="py-2 pr-4">{readable(assignment.expires_at)}</td>
                          <td className="py-2">
                            <button
                              type="button"
                              className={`${buttonClass} border-red-300 text-red-700`}
                              onClick={() => {
                                setPendingAction({
                                  kind: "role-assignment",
                                  id: String(assignment.role_id),
                                  userId: assignmentUserId.trim(),
                                  operation: "revoke",
                                  label: "Revoke platform role",
                                  subject: String(assignment.role_name ?? assignment.role_id),
                                });
                                setReason("");
                                setActionError("");
                              }}
                            >
                              Revoke
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          )}

          {!loading && active === "configuration" && (
            <form
              className="mb-5 grid gap-3 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4 sm:grid-cols-2"
              onSubmit={(event) => {
                event.preventDefault();
                try {
                  const value = JSON.parse(configurationForm.value) as unknown;
                  if (value !== null && (typeof value !== "object" || Array.isArray(value)))
                    throw new Error("Value must be a JSON object or null.");
                  void createRecord("/configurations", { ...configurationForm, value }, () =>
                    setConfigurationForm({
                      key: "",
                      value: "{}",
                      value_type: "json",
                      category: "platform",
                      description: "",
                    }),
                  );
                } catch (cause) {
                  setFormError(cause instanceof Error ? cause.message : "Invalid JSON.");
                }
              }}
            >
              <h3 className="font-semibold text-[var(--color-text)] sm:col-span-2">
                Add platform configuration
              </h3>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Key
                <input
                  required
                  pattern="[A-Za-z][A-Za-z0-9._-]*"
                  value={configurationForm.key}
                  onChange={(event) =>
                    setConfigurationForm({ ...configurationForm, key: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Value type
                <select
                  value={configurationForm.value_type}
                  onChange={(event) =>
                    setConfigurationForm({ ...configurationForm, value_type: event.target.value })
                  }
                  className={inputClass}
                >
                  {["string", "integer", "float", "boolean", "json", "duration"].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                Category
                <input
                  required
                  value={configurationForm.category}
                  onChange={(event) =>
                    setConfigurationForm({ ...configurationForm, category: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)]">
                JSON value
                <textarea
                  rows={2}
                  value={configurationForm.value}
                  onChange={(event) =>
                    setConfigurationForm({ ...configurationForm, value: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <label className="text-sm text-[var(--color-text-secondary)] sm:col-span-2">
                Description
                <input
                  value={configurationForm.description}
                  onChange={(event) =>
                    setConfigurationForm({ ...configurationForm, description: event.target.value })
                  }
                  className={inputClass}
                />
              </label>
              <button
                disabled={formBusy}
                className={`${buttonClass} sm:col-span-2 sm:justify-self-start`}
              >
                {formBusy ? "Creating…" : "Add configuration"}
              </button>
            </form>
          )}

          {formError && (
            <p
              role="alert"
              className="mb-4 rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
            >
              {formError}
            </p>
          )}

          {!loading && active === "analytics" && platformAnalytics && (
            <div className="space-y-4">
              {Object.entries(platformAnalytics)
                .filter(
                  ([key, value]) =>
                    key !== "module_adoption" &&
                    value &&
                    typeof value === "object" &&
                    !Array.isArray(value),
                )
                .map(([section, values]) => (
                  <section
                    key={section}
                    className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4"
                  >
                    <h3 className="font-semibold text-[var(--color-text)]">
                      {displayKey(section)}
                    </h3>
                    <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                      {Object.entries(values as Row).map(([key, value]) => (
                        <article
                          key={key}
                          className="rounded-lg border border-[var(--color-border)] p-3"
                        >
                          <p className="text-xs font-semibold uppercase text-[var(--color-text-muted)]">
                            {displayKey(key)}
                          </p>
                          <p className="mt-2 font-semibold text-[var(--color-text)]">
                            {readable(value)}
                          </p>
                        </article>
                      ))}
                    </div>
                  </section>
                ))}
              {moduleAnalytics && (
                <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-4">
                  <h3 className="font-semibold text-[var(--color-text)]">Module usage</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                    {Object.entries(moduleAnalytics).map(([module, values]) => (
                      <article
                        key={module}
                        className="rounded-lg border border-[var(--color-border)] p-3"
                      >
                        <p className="font-semibold text-[var(--color-text)]">
                          {displayKey(module)}
                        </p>
                        {Object.entries(values as Row).map(([key, value]) => (
                          <p key={key} className="mt-2 text-sm text-[var(--color-text-secondary)]">
                            {displayKey(key)}: {readable(value)}
                          </p>
                        ))}
                      </article>
                    ))}
                  </div>
                </section>
              )}
            </div>
          )}

          {!loading && active !== "overview" && active !== "analytics" && !error && (
            <>
              <label className="mb-4 block max-w-md text-sm font-medium text-[var(--color-text-secondary)]">
                Filter records
                <input
                  value={query}
                  onChange={(event) => setQuery(event.target.value)}
                  placeholder={`Search ${selected.label.toLowerCase()}…`}
                  className={inputClass}
                />
              </label>
              <div className="overflow-hidden rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]">
                {columns.length > 0 && rows.length > 0 ? (
                  <div className="overflow-x-auto">
                    <table className="w-full border-collapse text-left text-sm">
                      <thead className="bg-[var(--color-surface-subtle)] text-xs uppercase tracking-wide text-[var(--color-text-muted)]">
                        <tr>
                          {columns.map((key) => (
                            <th
                              key={key}
                              scope="col"
                              className="whitespace-nowrap px-4 py-3 font-semibold"
                            >
                              {displayKey(key)}
                            </th>
                          ))}
                          {[
                            "tenants",
                            "users",
                            "memberships",
                            "sessions",
                            "incidents",
                            "security",
                            "jobs",
                            "feature-flags",
                            "maintenance",
                            "support",
                            "roles",
                            "configuration",
                            "billing",
                          ].includes(active) && (
                            <th scope="col" className="px-4 py-3 font-semibold">
                              Actions
                            </th>
                          )}
                        </tr>
                      </thead>
                      <tbody>
                        {rows.map((row, index) => {
                          const key = String(
                            row.id ??
                              row.membership_id ??
                              row.organization_id ??
                              row.user_id ??
                              row.event_id ??
                              row.key ??
                              index,
                          );
                          return (
                            <tr
                              key={key}
                              className="border-t border-[var(--color-border)] align-top text-[var(--color-text-secondary)]"
                            >
                              {columns.map((column) => (
                                <td key={column} className="max-w-[280px] px-4 py-3">
                                  {readable(row[column])}
                                </td>
                              ))}
                              {[
                                "tenants",
                                "users",
                                "memberships",
                                "sessions",
                                "incidents",
                                "security",
                                "jobs",
                                "feature-flags",
                                "maintenance",
                                "support",
                                "roles",
                                "configuration",
                                "billing",
                              ].includes(active) && (
                                <td className="whitespace-nowrap px-4 py-3">
                                  {rowActions(row) ?? (
                                    <span className="text-xs text-[var(--color-text-muted)]">
                                      No action available
                                    </span>
                                  )}
                                </td>
                              )}
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                ) : scalarEntries.length > 0 ? (
                  <div className="grid gap-3 p-4 sm:grid-cols-2 xl:grid-cols-3">
                    {scalarEntries.map(([key, value]) => (
                      <article
                        key={key}
                        className="rounded-lg border border-[var(--color-border)] p-4"
                      >
                        <p className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
                          {displayKey(key)}
                        </p>
                        <p className="mt-2 break-words text-sm font-medium text-[var(--color-text)]">
                          {readable(value)}
                        </p>
                      </article>
                    ))}
                  </div>
                ) : (
                  <div className="px-6 py-12 text-center">
                    <h3 className="font-semibold text-[var(--color-text)]">
                      {data ? "No records to show" : "No data available"}
                    </h3>
                    <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
                      The API returned no records for this section or filter.
                    </p>
                  </div>
                )}
              </div>

              {pendingAction && (
                <div className="mt-4 rounded-xl border border-amber-300 bg-amber-50 p-5 text-amber-950">
                  <h3 className="font-semibold">
                    {pendingAction.label}: {pendingAction.subject}?
                  </h3>
                  <p className="mt-1 text-sm">
                    The API validates your platform permissions and the record’s current state
                    before applying this operation.
                  </p>
                  {actionNeedsReason(pendingAction) && (
                    <label className="mt-4 block text-sm font-medium">
                      Reason / support ticket
                      <textarea
                        value={reason}
                        onChange={(event) => setReason(event.target.value)}
                        rows={3}
                        maxLength={512}
                        className="mt-1 block w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                  )}
                  {actionError && (
                    <p role="alert" className="mt-2 text-sm font-medium text-red-800">
                      {actionError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={(actionNeedsReason(pendingAction) && !reason.trim()) || actionBusy}
                      onClick={() => void applyAction()}
                      className="rounded-lg bg-amber-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
                    >
                      {actionBusy ? "Saving…" : "Confirm"}
                    </button>
                    <button
                      type="button"
                      disabled={actionBusy}
                      onClick={() => {
                        setPendingAction(null);
                        setReason("");
                        setActionError("");
                      }}
                      className="rounded-lg border border-amber-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {tenantEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Edit organization details</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium">
                      Organization name
                      <input
                        value={tenantEdit.name}
                        onChange={(event) =>
                          setTenantEdit({ ...tenantEdit, name: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Country code
                      <input
                        maxLength={2}
                        value={tenantEdit.country}
                        onChange={(event) =>
                          setTenantEdit({ ...tenantEdit, country: event.target.value })
                        }
                        placeholder="US"
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Timezone
                      <input
                        value={tenantEdit.timezone}
                        onChange={(event) =>
                          setTenantEdit({ ...tenantEdit, timezone: event.target.value })
                        }
                        placeholder="America/New_York"
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Default currency
                      <input
                        maxLength={3}
                        value={tenantEdit.default_currency}
                        onChange={(event) =>
                          setTenantEdit({ ...tenantEdit, default_currency: event.target.value })
                        }
                        placeholder="USD"
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                  </div>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => void saveTenant()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save details"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setTenantEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {incidentEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Assign incident: {incidentEdit.title}</h3>
                  <label className="mt-3 block text-sm font-medium">
                    Assigned user ID
                    <input
                      value={incidentEdit.assigned_to_user_id}
                      onChange={(event) =>
                        setIncidentEdit({
                          ...incidentEdit,
                          assigned_to_user_id: event.target.value,
                        })
                      }
                      placeholder="UUID; leave blank to unassign"
                      className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                    />
                  </label>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => void saveIncidentAssignment()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save assignment"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setIncidentEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {billingEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">
                    Update subscription: {billingEdit.organizationName}
                  </h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium">
                      Plan name
                      <input
                        value={billingEdit.plan}
                        onChange={(event) =>
                          setBillingEdit({ ...billingEdit, plan: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Billing cycle
                      <select
                        value={billingEdit.billing_cycle}
                        onChange={(event) =>
                          setBillingEdit({ ...billingEdit, billing_cycle: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      >
                        {["day", "week", "month", "year"].map((cycle) => (
                          <option key={cycle} value={cycle}>
                            {displayKey(cycle)}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => void saveBillingEdit()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save subscription"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setBillingEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {flagEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Edit feature flag rollout</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium">
                      Name
                      <input
                        value={flagEdit.name}
                        onChange={(event) => setFlagEdit({ ...flagEdit, name: event.target.value })}
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Strategy
                      <select
                        value={flagEdit.rollout_strategy}
                        onChange={(event) =>
                          setFlagEdit({ ...flagEdit, rollout_strategy: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      >
                        {["global", "tenant", "role", "percentage", "scheduled"].map((strategy) => (
                          <option key={strategy}>{strategy}</option>
                        ))}
                      </select>
                    </label>
                    {flagEdit.rollout_strategy === "percentage" && (
                      <label className="text-sm font-medium">
                        Rollout percentage
                        <input
                          type="number"
                          min="0"
                          max="100"
                          value={flagEdit.rollout_percentage}
                          onChange={(event) =>
                            setFlagEdit({ ...flagEdit, rollout_percentage: event.target.value })
                          }
                          className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                        />
                      </label>
                    )}
                    <label className="text-sm font-medium sm:col-span-2">
                      Description
                      <input
                        value={flagEdit.description}
                        onChange={(event) =>
                          setFlagEdit({ ...flagEdit, description: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                  </div>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy || !flagEdit.name.trim()}
                      onClick={() => void saveFeatureFlag()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save rollout"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setFlagEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {maintenanceEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Edit maintenance: {maintenanceEdit.name}</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium">
                      Start
                      <input
                        type="datetime-local"
                        value={maintenanceEdit.scheduled_start}
                        onChange={(event) =>
                          setMaintenanceEdit({
                            ...maintenanceEdit,
                            scheduled_start: event.target.value,
                          })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      End
                      <input
                        type="datetime-local"
                        value={maintenanceEdit.scheduled_end}
                        onChange={(event) =>
                          setMaintenanceEdit({
                            ...maintenanceEdit,
                            scheduled_end: event.target.value,
                          })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium sm:col-span-2">
                      Affected services, comma separated
                      <input
                        value={maintenanceEdit.affected_services}
                        onChange={(event) =>
                          setMaintenanceEdit({
                            ...maintenanceEdit,
                            affected_services: event.target.value,
                          })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                  </div>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => void saveMaintenance()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save maintenance"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setMaintenanceEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {roleEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Edit platform role</h3>
                  <div className="mt-3 grid gap-3 sm:grid-cols-2">
                    <label className="text-sm font-medium">
                      Display name
                      <input
                        value={roleEdit.display_name}
                        onChange={(event) =>
                          setRoleEdit({ ...roleEdit, display_name: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium">
                      Permissions, comma separated
                      <input
                        value={roleEdit.permissions}
                        onChange={(event) =>
                          setRoleEdit({ ...roleEdit, permissions: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                    <label className="text-sm font-medium sm:col-span-2">
                      Description
                      <input
                        value={roleEdit.description}
                        onChange={(event) =>
                          setRoleEdit({ ...roleEdit, description: event.target.value })
                        }
                        className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                      />
                    </label>
                  </div>
                  {formError && (
                    <p role="alert" className="mt-2 text-sm text-red-800">
                      {formError}
                    </p>
                  )}
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={
                        formBusy || !roleEdit.display_name.trim() || !roleEdit.permissions.trim()
                      }
                      onClick={() => void saveRole()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save role"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setRoleEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}

              {configEdit && (
                <div className="mt-4 rounded-xl border border-sky-300 bg-sky-50 p-5 text-sky-950">
                  <h3 className="font-semibold">Edit configuration: {configEdit.key}</h3>
                  <label className="mt-3 block text-sm font-medium">
                    JSON value
                    <textarea
                      rows={6}
                      value={configEdit.value}
                      onChange={(event) =>
                        setConfigEdit({ ...configEdit, value: event.target.value })
                      }
                      className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 font-mono text-sm text-slate-900"
                    />
                  </label>
                  <label className="mt-3 block text-sm font-medium">
                    Change reason
                    <input
                      value={configEdit.changeReason}
                      onChange={(event) =>
                        setConfigEdit({ ...configEdit, changeReason: event.target.value })
                      }
                      className="mt-1 block w-full rounded-lg border border-sky-300 bg-white px-3 py-2 text-slate-900"
                    />
                  </label>
                  <div className="mt-3 flex gap-2">
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => void saveConfiguration()}
                      className="rounded-lg bg-sky-900 px-4 py-2 text-sm font-semibold text-white"
                    >
                      {formBusy ? "Saving…" : "Save value"}
                    </button>
                    <button
                      type="button"
                      disabled={formBusy}
                      onClick={() => setConfigEdit(null)}
                      className="rounded-lg border border-sky-400 px-4 py-2 text-sm font-semibold"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </main>
  );
}
