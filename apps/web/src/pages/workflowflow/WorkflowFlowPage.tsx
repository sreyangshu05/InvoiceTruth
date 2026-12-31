import { useCallback, useEffect, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";
import { formatDate } from "@/lib/format";

type Definition = {
  id: string;
  code: string;
  name: string;
  description: string | null;
  category: string | null;
  status: string;
  current_version_id: string | null;
  created_at: string;
};
type Version = {
  id: string;
  definition_id: string;
  version_number: number;
  status: string;
  change_summary: string | null;
  published_at: string;
  activated_at: string | null;
};
type Node = {
  id: string;
  version_id: string;
  node_key: string;
  node_type: string;
  name: string;
  description: string | null;
  config: Record<string, unknown>;
  position_x: number;
  position_y: number;
  is_active: boolean;
};
type Transition = {
  id: string;
  from_node_id: string;
  to_node_id: string;
  label: string | null;
  is_default: boolean;
  priority: number;
};
type Graph = {
  version_id: string;
  version_number: number;
  nodes: Node[];
  transitions: Transition[];
  conditions: Array<{
    id: string;
    condition_key: string;
    description: string | null;
    expression: Record<string, unknown>;
  }>;
};
type Validation = {
  is_valid: boolean;
  errors: string[];
  warnings: string[];
  node_count: number;
  transition_count: number;
  has_start_node: boolean;
  has_end_node: boolean;
  unreachable_nodes: string[];
};
type Approval = {
  id: string;
  execution_id: string;
  title: string;
  description: string | null;
  status: string;
  amount: string | null;
  currency: string | null;
  due_at: string | null;
  stage: number;
  strategy: string;
  eligible_approver_user_ids: string[];
  created_at: string;
};
type Execution = {
  id: string;
  version_id: string;
  status: string;
  current_node_ids: string[];
  context: Record<string, unknown>;
  started_at: string | null;
  completed_at: string | null;
  error_message: string | null;
  created_at: string;
};
type Task = {
  id: string;
  execution_id: string;
  title: string;
  description: string | null;
  status: string;
  priority: string;
  due_at: string | null;
  node_key: string;
  completion_outcome: string | null;
};
type Dashboard = {
  active_workflows: number;
  pending_approvals: number;
  assigned_tasks: number;
  overdue_tasks: number;
  escalated_cases: number;
  blocked_workflows: number;
  completed_today: number;
  failed_executions: number;
  sla_breaches: number;
};
type Tab = "overview" | "designer" | "approvals" | "executions" | "tasks";

const base = "/workflowflow";
const panel =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const field =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const nodeTypes = [
  "start",
  "task",
  "approval",
  "condition",
  "branch",
  "assignment",
  "notification",
  "delay",
  "escalation",
  "human_review",
  "end",
];
const errorMessage = (error: unknown) => {
  const response = (error as { response?: { data?: { detail?: string; title?: string } } })
    ?.response?.data;
  return (
    response?.detail ??
    response?.title ??
    (error instanceof Error ? error.message : "The request failed.")
  );
};
const display = (value: string) => value.replaceAll("_", " ");

export function WorkflowFlowPage() {
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [searchParams, setSearchParams] = useSearchParams();
  const [tab, setTab] = useState<Tab>(() =>
    searchParams.get("tab") === "tasks" ? "tasks" : "overview",
  );
  const [dashboard, setDashboard] = useState<Dashboard | null>(null);
  const [definitions, setDefinitions] = useState<Definition[]>([]);
  const [versions, setVersions] = useState<Version[]>([]);
  const [graph, setGraph] = useState<Graph | null>(null);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [executions, setExecutions] = useState<Execution[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [validation, setValidation] = useState<Validation | null>(null);
  const [selectedDefinition, setSelectedDefinition] = useState("");
  const [selectedVersion, setSelectedVersion] = useState("");
  const [selectedExecution, setSelectedExecution] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [definitionForm, setDefinitionForm] = useState({
    code: "",
    name: "",
    description: "",
    category: "",
  });
  const [nodeForm, setNodeForm] = useState({
    node_key: "",
    node_type: "task",
    name: "",
    description: "",
    config: "{}",
  });
  const [transitionForm, setTransitionForm] = useState({
    from_node_id: "",
    to_node_id: "",
    label: "",
    is_default: false,
  });
  const [executionContext, setExecutionContext] = useState("{}");
  const [decisionReason, setDecisionReason] = useState<Record<string, string>>({});
  const requestedTaskId = searchParams.get("task");
  const activeTab: Tab = searchParams.get("tab") === "tasks" ? "tasks" : tab;

  useEffect(() => {
    if (!requestedTaskId || tasks.some((task) => task.id === requestedTaskId)) return;
    let active = true;
    apiClient
      .get<Task>(`${base}/tasks/${encodeURIComponent(requestedTaskId)}`)
      .then((response) => {
        if (active) {
          setTasks((current) =>
            current.some((task) => task.id === response.data.id)
              ? current
              : [...current, response.data],
          );
        }
      })
      .catch(() => {
        if (active) setError("The selected task is unavailable for your current access.");
      });
    return () => {
      active = false;
    };
  }, [requestedTaskId, tasks]);

  useEffect(() => {
    if (!requestedTaskId || !tasks.some((task) => task.id === requestedTaskId)) return;
    const row = document.getElementById(`workflow-task-${requestedTaskId}`);
    row?.scrollIntoView?.({ block: "center" });
    row?.focus({ preventScroll: true });
  }, [requestedTaskId, tasks]);

  const canRead = capabilities.has("workflow.read");
  const canReadApprovals = capabilities.has("approval.read");
  const canConfigure = capabilities.has("workflow.configure");
  const canExecute = capabilities.has("workflow.execute");
  const canManage = capabilities.has("workflow.manage");
  const canApprove = capabilities.has("approval.decide");
  const selected = definitions.find((definition) => definition.id === selectedDefinition) ?? null;
  const selectedDefinitionId = selected?.id ?? "";
  const activeVersion = (definition: Definition) =>
    versions.find(
      (item) => item.id === definition.current_version_id && item.status === "active",
    ) ??
    (definition.status === "active" && definition.current_version_id
      ? {
          id: definition.current_version_id,
          definition_id: definition.id,
          version_number: 0,
          status: "active",
          change_summary: null,
          published_at: definition.created_at,
          activated_at: null,
        }
      : null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    if (!canRead && !canReadApprovals) {
      setError("Your organization role does not include workflow.read or approval.read.");
      setLoading(false);
      return;
    }
    const [dashboardResult, definitionResult, approvalResult, executionResult, taskResult] =
      await Promise.allSettled([
        canRead
          ? apiClient.get<Dashboard>(`${base}/dashboard/overview`)
          : Promise.reject(new Error("Capability unavailable")),
        canRead
          ? apiClient.get<Definition[]>(`${base}/definitions?limit=100&offset=0`)
          : Promise.reject(new Error("Capability unavailable")),
        canReadApprovals
          ? apiClient.get<Approval[]>(`${base}/approvals/my-approvals?limit=100`)
          : Promise.reject(new Error("Capability unavailable")),
        canRead
          ? apiClient.get<Execution[]>(`${base}/executions?limit=100&offset=0`)
          : Promise.reject(new Error("Capability unavailable")),
        canRead
          ? apiClient.get<Task[]>(`${base}/tasks/my-tasks?limit=100&offset=0`)
          : Promise.reject(new Error("Capability unavailable")),
      ]);
    if (dashboardResult.status === "fulfilled") setDashboard(dashboardResult.value.data);
    else setDashboard(null);
    if (definitionResult.status === "fulfilled") {
      setDefinitions(definitionResult.value.data);
      setSelectedDefinition((current) =>
        current && definitionResult.value.data.some((item) => item.id === current)
          ? current
          : (definitionResult.value.data[0]?.id ?? ""),
      );
    } else setDefinitions([]);
    if (approvalResult.status === "fulfilled") setApprovals(approvalResult.value.data);
    else setApprovals([]);
    if (executionResult.status === "fulfilled") setExecutions(executionResult.value.data);
    else setExecutions([]);
    if (taskResult.status === "fulfilled") setTasks(taskResult.value.data);
    else setTasks([]);
    const failures = [
      dashboardResult,
      definitionResult,
      approvalResult,
      executionResult,
      taskResult,
    ].filter((result) => result.status === "rejected").length;
    if (failures === 5)
      setError("WorkflowFlow data could not be loaded. Verify the API and organization session.");
    else if (failures)
      setNotice(
        "Some workflow areas are hidden or unavailable for your role; other sections are ready.",
      );
    setLoading(false);
  }, [canRead, canReadApprovals]);

  const loadVersions = useCallback(
    async (definitionId: string) => {
      if (!definitionId) {
        setVersions([]);
        setSelectedVersion("");
        setGraph(null);
        return;
      }
      try {
        const result = await apiClient.get<Version[]>(
          `${base}/definitions/${definitionId}/versions?limit=100&offset=0`,
        );
        setVersions(result.data);
        const def = definitions.find((item) => item.id === definitionId);
        const next =
          def?.current_version_id && result.data.some((item) => item.id === def.current_version_id)
            ? def.current_version_id
            : (result.data[0]?.id ?? "");
        setSelectedVersion(next);
      } catch {
        setVersions([]);
        setSelectedVersion("");
        setGraph(null);
      }
    },
    [definitions],
  );

  const loadGraph = useCallback(async (versionId: string) => {
    if (!versionId) {
      setGraph(null);
      setValidation(null);
      return;
    }
    try {
      const result = await apiClient.get<Graph>(`${base}/designer/versions/${versionId}/graph`);
      setGraph(result.data);
      setValidation(null);
    } catch (cause) {
      setError(errorMessage(cause));
    }
  }, []);

  useEffect(() => {
    if (!capabilitiesLoading) void load();
  }, [capabilitiesLoading, load]);
  useEffect(() => {
    if (selectedDefinition) void loadVersions(selectedDefinition);
  }, [selectedDefinition, definitions, loadVersions]);
  useEffect(() => {
    if (selectedVersion) void loadGraph(selectedVersion);
  }, [selectedVersion, loadGraph]);

  async function act(action: () => Promise<unknown>, success: string, refresh = true) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(success);
      if (refresh) await load();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function createDefinition(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<Definition>(`${base}/definitions`, {
        code: definitionForm.code.trim(),
        name: definitionForm.name.trim(),
        description: definitionForm.description || null,
        category: definitionForm.category || null,
        tags: [],
        is_template: false,
      });
      setDefinitionForm({ code: "", name: "", description: "", category: "" });
      setSelectedDefinition(result.data.id);
      setNotice("Workflow definition created. Start a version to open its designer.");
      await load();
      setSelectedDefinition(result.data.id);
      setTab("designer");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function startVersion() {
    if (!selected) return;
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<Version>(`${base}/definitions/${selected.id}/publish`, {
        change_summary: "Initial workflow graph",
      });
      setNotice(
        `Version ${result.data.version_number} created. Add nodes, connect them, validate, then activate.`,
      );
      await load();
      await loadVersions(selected.id);
      setSelectedVersion(result.data.id);
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function createNode(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedVersion) return;
    setBusy(true);
    setError(null);
    try {
      const config = JSON.parse(nodeForm.config) as Record<string, unknown>;
      await apiClient.post(`${base}/designer/versions/${selectedVersion}/nodes`, {
        node_key: nodeForm.node_key.trim(),
        node_type: nodeForm.node_type,
        name: nodeForm.name.trim(),
        description: nodeForm.description || null,
        config,
        position_x: graph?.nodes.length ? graph.nodes.length * 220 : 0,
        position_y: 0,
      });
      setNodeForm({ node_key: "", node_type: "task", name: "", description: "", config: "{}" });
      setNotice("Workflow step added.");
      await loadGraph(selectedVersion);
    } catch (cause) {
      setError(
        cause instanceof SyntaxError
          ? "Step configuration must be valid JSON."
          : errorMessage(cause),
      );
    } finally {
      setBusy(false);
    }
  }
  async function addTransition(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedVersion) return;
    await act(
      async () =>
        apiClient.post(`${base}/designer/versions/${selectedVersion}/transitions`, {
          from_node_id: transitionForm.from_node_id,
          to_node_id: transitionForm.to_node_id,
          label: transitionForm.label || null,
          priority: 0,
          is_default: transitionForm.is_default,
        }),
      "Workflow path connected.",
      false,
    );
    await loadGraph(selectedVersion);
  }
  async function validate() {
    if (!selectedVersion) return;
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<Validation>(
        `${base}/designer/versions/${selectedVersion}/validate`,
        {},
      );
      setValidation(result.data);
      setNotice(
        result.data.is_valid
          ? "Workflow graph passed validation."
          : "Workflow graph needs changes before activation.",
      );
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function startExecution(definition: Definition) {
    const active = activeVersion(definition);
    if (!active) {
      setError("Activate a validated version before starting an execution.");
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const context = JSON.parse(executionContext) as Record<string, unknown>;
      await apiClient.post(`${base}/executions`, { version_id: active.id, context });
      setNotice(`${definition.name} execution started.`);
      await load();
    } catch (cause) {
      setError(
        cause instanceof SyntaxError
          ? "Execution context must be valid JSON."
          : errorMessage(cause),
      );
    } finally {
      setBusy(false);
    }
  }
  async function decide(approval: Approval, decision: "approve" | "reject" | "request-changes") {
    const suffix = decision === "request-changes" ? "request-changes" : decision;
    await act(
      () =>
        apiClient.post(`${base}/approvals/${approval.id}/${suffix}`, {
          decision: decision === "request-changes" ? "request_changes" : decision,
          reason: decisionReason[approval.id] || null,
        }),
      `Approval ${display(decision)} recorded.`,
    );
  }
  async function completeTask(task: Task, outcome: string) {
    await act(
      () =>
        apiClient.post(`${base}/tasks/${task.id}/complete`, {
          outcome,
          notes: null,
          task_data: null,
        }),
      `Task ${task.title} completed.`,
    );
  }
  async function executionAction(execution: Execution, action: "pause" | "resume" | "cancel") {
    await act(
      () =>
        apiClient.post(
          `${base}/executions/${execution.id}/${action}`,
          action === "cancel" ? undefined : {},
        ),
      `Execution ${action} requested.`,
    );
  }

  if (capabilitiesLoading || loading)
    return (
      <PageFrame
        title="WorkflowFlow"
        description="Design business workflows, route approvals, and track execution."
      >
        <LoadingState />
      </PageFrame>
    );
  if (error && !definitions.length && !approvals.length && !executions.length && !tasks.length)
    return (
      <PageFrame
        title="WorkflowFlow"
        description="Design business workflows, route approvals, and track execution."
      >
        <ErrorState
          title="WorkflowFlow unavailable"
          description={error}
          onRetry={() => void load()}
        />
      </PageFrame>
    );
  const metric = (title: string, value: string | number) => (
    <article className={panel}>
      <p className="text-sm text-[var(--color-text-secondary)]">{title}</p>
      <p className="mt-2 text-2xl font-bold">{value}</p>
    </article>
  );

  return (
    <PageFrame
      title="WorkflowFlow"
      description="Design business workflows, route approvals, and track execution."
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
      <nav
        aria-label="WorkflowFlow sections"
        className="flex flex-wrap gap-2 border-b border-[var(--color-border)] pb-3"
      >
        {(["overview", "designer", "approvals", "executions", "tasks"] as const).map((item) => (
          <Button
            key={item}
            size="sm"
            variant={activeTab === item ? "primary" : "outline"}
            onClick={() => {
              setTab(item);
              setSearchParams(
                (current) => {
                  const next = new URLSearchParams(current);
                  if (item === "tasks") next.set("tab", "tasks");
                  else next.delete("tab");
                  if (item !== "tasks") next.delete("task");
                  return next;
                },
                { replace: true },
              );
            }}
          >
            {item === "overview"
              ? "Overview"
              : item === "designer"
                ? "Designer"
                : item === "approvals"
                  ? `Approvals (${approvals.length})`
                  : item === "executions"
                    ? `Executions (${executions.length})`
                    : `My tasks (${tasks.length})`}
          </Button>
        ))}
      </nav>

      {activeTab === "overview" && (
        <div className="space-y-5">
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {metric("Active workflows", dashboard?.active_workflows ?? 0)}
            {metric("Pending approvals", dashboard?.pending_approvals ?? approvals.length)}
            {metric(
              "My assigned tasks",
              dashboard?.assigned_tasks ??
                tasks.filter((task) => !["completed", "cancelled"].includes(task.status)).length,
            )}
            {metric("Overdue tasks", dashboard?.overdue_tasks ?? 0)}
            {metric(
              "Blocked executions",
              dashboard?.blocked_workflows ??
                executions.filter((item) => item.status === "blocked").length,
            )}
            {metric(
              "Failed executions",
              dashboard?.failed_executions ??
                executions.filter((item) => item.status === "failed").length,
            )}
          </section>
          <section className="grid gap-5 xl:grid-cols-2">
            <div className={`${panel} overflow-x-auto`}>
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-lg font-semibold">Workflow definitions</h2>
                <Button size="sm" onClick={() => setTab("designer")}>
                  Open designer
                </Button>
              </div>
              {definitions.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Workflow</th>
                      <th className="py-2 pr-3">State</th>
                      <th className="py-2">Action</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {definitions.slice(0, 8).map((definition) => (
                      <tr key={definition.id}>
                        <td className="py-3 pr-3">
                          <strong>{definition.name}</strong>
                          <div className="text-xs text-[var(--color-text-secondary)]">
                            {definition.code}
                          </div>
                        </td>
                        <td className="py-3 pr-3 capitalize">{display(definition.status)}</td>
                        <td className="py-3">
                          {canExecute && activeVersion(definition) && (
                            <Button
                              size="sm"
                              disabled={busy}
                              onClick={() => void startExecution(definition)}
                            >
                              Start
                            </Button>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No workflows created yet.
                </p>
              )}
            </div>
            <div className={`${panel} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Latest executions</h2>
              {executions.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Execution</th>
                      <th className="py-2 pr-3">Status</th>
                      <th className="py-2">Started</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {executions.slice(0, 8).map((execution) => (
                      <tr key={execution.id}>
                        <td className="py-3 pr-3 font-mono text-xs">{execution.id.slice(0, 12)}</td>
                        <td className="py-3 pr-3 capitalize">{display(execution.status)}</td>
                        <td className="py-3">
                          {execution.started_at ? formatDate(execution.started_at) : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  Execution history will appear after a workflow starts.
                </p>
              )}
            </div>
          </section>
        </div>
      )}

      {activeTab === "designer" && (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-[minmax(260px,0.8fr)_minmax(0,1.7fr)]">
            <section className={`${panel} space-y-4`}>
              <div>
                <h2 className="text-lg font-semibold">Create workflow</h2>
                <p className="text-sm text-[var(--color-text-secondary)]">
                  Create a reusable workflow definition for this organization.
                </p>
              </div>
              <form onSubmit={(event) => void createDefinition(event)} className="space-y-3">
                <label className="block text-sm">
                  Code
                  <input
                    required
                    pattern="[a-z][a-z0-9_]*"
                    maxLength={64}
                    value={definitionForm.code}
                    onChange={(event) =>
                      setDefinitionForm({ ...definitionForm, code: event.target.value })
                    }
                    className={field}
                  />
                </label>
                <label className="block text-sm">
                  Name
                  <input
                    required
                    maxLength={255}
                    value={definitionForm.name}
                    onChange={(event) =>
                      setDefinitionForm({ ...definitionForm, name: event.target.value })
                    }
                    className={field}
                  />
                </label>
                <label className="block text-sm">
                  Category
                  <input
                    maxLength={64}
                    value={definitionForm.category}
                    onChange={(event) =>
                      setDefinitionForm({ ...definitionForm, category: event.target.value })
                    }
                    className={field}
                  />
                </label>
                <label className="block text-sm">
                  Description
                  <textarea
                    rows={2}
                    maxLength={2000}
                    value={definitionForm.description}
                    onChange={(event) =>
                      setDefinitionForm({ ...definitionForm, description: event.target.value })
                    }
                    className={field}
                  />
                </label>
                <Button type="submit" disabled={busy || !canConfigure}>
                  Create definition
                </Button>
              </form>
            </section>
            <section className={`${panel} space-y-4`}>
              <div className="grid gap-3 sm:grid-cols-2">
                <label className="block text-sm">
                  Workflow
                  <select
                    value={selectedDefinition}
                    onChange={(event) => setSelectedDefinition(event.target.value)}
                    className={field}
                  >
                    <option value="">Select a workflow</option>
                    {definitions.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.name} ({display(item.status)})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="block text-sm">
                  Version
                  <select
                    value={selectedVersion}
                    onChange={(event) => setSelectedVersion(event.target.value)}
                    className={field}
                  >
                    <option value="">Select version</option>
                    {versions.map((item) => (
                      <option key={item.id} value={item.id}>
                        v{item.version_number} · {display(item.status)}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              {selected && !selectedVersion && (
                <div className="rounded border border-[var(--color-border)] p-4">
                  <p className="mb-3 text-sm">
                    This workflow has no version yet. Start one to build and validate its graph.
                  </p>
                  <Button disabled={busy || !canConfigure} onClick={() => void startVersion()}>
                    Start workflow version
                  </Button>
                </div>
              )}
              {selectedVersion && graph && (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-[var(--color-border)] p-3">
                    <p className="text-sm">
                      Version {graph.version_number} · {graph.nodes.length} steps ·{" "}
                      {graph.transitions.length} paths
                    </p>
                    <div className="flex gap-2">
                      <Button
                        size="sm"
                        variant="outline"
                        disabled={busy}
                        onClick={() => void validate()}
                      >
                        Validate graph
                      </Button>
                      <Button
                        size="sm"
                        disabled={
                          busy || !canConfigure || !validation?.is_valid || !selectedDefinitionId
                        }
                        onClick={() =>
                          void act(
                            () =>
                              apiClient.post(
                                `${base}/definitions/${selectedDefinitionId}/activate?version_id=${selectedVersion}`,
                                {},
                              ),
                            "Workflow version activated.",
                          )
                        }
                      >
                        Activate version
                      </Button>
                    </div>
                  </div>
                  {validation && (
                    <div
                      role="status"
                      className={`rounded border p-3 text-sm ${validation.is_valid ? "border-emerald-300 bg-emerald-50" : "border-amber-300 bg-amber-50"}`}
                    >
                      <strong>
                        {validation.is_valid ? "Graph is valid" : "Graph needs changes"}
                      </strong>
                      {[...validation.errors, ...validation.warnings].map((item) => (
                        <p key={item} className="mt-1">
                          {item}
                        </p>
                      ))}
                    </div>
                  )}
                  <div className="grid gap-5 lg:grid-cols-2">
                    <form
                      onSubmit={(event) => void createNode(event)}
                      className="space-y-3 rounded border border-[var(--color-border)] p-4"
                    >
                      <h3 className="font-semibold">Add workflow step</h3>
                      <label className="block text-sm">
                        Key
                        <input
                          required
                          pattern="[a-z][a-z0-9_]*"
                          maxLength={64}
                          value={nodeForm.node_key}
                          onChange={(event) =>
                            setNodeForm({ ...nodeForm, node_key: event.target.value })
                          }
                          className={field}
                        />
                      </label>
                      <label className="block text-sm">
                        Type
                        <select
                          value={nodeForm.node_type}
                          onChange={(event) =>
                            setNodeForm({ ...nodeForm, node_type: event.target.value })
                          }
                          className={field}
                        >
                          {nodeTypes.map((type) => (
                            <option key={type} value={type}>
                              {display(type)}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="block text-sm">
                        Name
                        <input
                          required
                          maxLength={255}
                          value={nodeForm.name}
                          onChange={(event) =>
                            setNodeForm({ ...nodeForm, name: event.target.value })
                          }
                          className={field}
                        />
                      </label>
                      <label className="block text-sm">
                        Description
                        <input
                          maxLength={1000}
                          value={nodeForm.description}
                          onChange={(event) =>
                            setNodeForm({ ...nodeForm, description: event.target.value })
                          }
                          className={field}
                        />
                      </label>
                      <label className="block text-sm">
                        Configuration JSON
                        <textarea
                          rows={3}
                          value={nodeForm.config}
                          onChange={(event) =>
                            setNodeForm({ ...nodeForm, config: event.target.value })
                          }
                          className={`${field} font-mono text-xs`}
                        />
                      </label>
                      <Button type="submit" disabled={busy || !canConfigure}>
                        Add step
                      </Button>
                    </form>
                    <div className="space-y-3 rounded border border-[var(--color-border)] p-4">
                      <h3 className="font-semibold">Connect steps</h3>
                      <form onSubmit={(event) => void addTransition(event)} className="space-y-3">
                        <label className="block text-sm">
                          From
                          <select
                            required
                            value={transitionForm.from_node_id}
                            onChange={(event) =>
                              setTransitionForm({
                                ...transitionForm,
                                from_node_id: event.target.value,
                              })
                            }
                            className={field}
                          >
                            <option value="">Select step</option>
                            {graph.nodes.map((node) => (
                              <option key={node.id} value={node.id}>
                                {node.name}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="block text-sm">
                          To
                          <select
                            required
                            value={transitionForm.to_node_id}
                            onChange={(event) =>
                              setTransitionForm({
                                ...transitionForm,
                                to_node_id: event.target.value,
                              })
                            }
                            className={field}
                          >
                            <option value="">Select step</option>
                            {graph.nodes.map((node) => (
                              <option key={node.id} value={node.id}>
                                {node.name}
                              </option>
                            ))}
                          </select>
                        </label>
                        <label className="block text-sm">
                          Path label
                          <input
                            maxLength={128}
                            value={transitionForm.label}
                            onChange={(event) =>
                              setTransitionForm({ ...transitionForm, label: event.target.value })
                            }
                            className={field}
                          />
                        </label>
                        <label className="flex items-center gap-2 text-sm">
                          <input
                            type="checkbox"
                            checked={transitionForm.is_default}
                            onChange={(event) =>
                              setTransitionForm({
                                ...transitionForm,
                                is_default: event.target.checked,
                              })
                            }
                          />
                          Default path
                        </label>
                        <Button
                          type="submit"
                          disabled={busy || !canConfigure || graph.nodes.length < 2}
                        >
                          Connect steps
                        </Button>
                      </form>
                    </div>
                  </div>
                  <div className="overflow-x-auto">
                    <h3 className="mb-2 font-semibold">Workflow graph</h3>
                    {graph.nodes.length ? (
                      <table className="w-full text-left text-sm">
                        <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                          <tr>
                            <th className="py-2 pr-3">Step</th>
                            <th className="py-2 pr-3">Type</th>
                            <th className="py-2">Outgoing paths</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-[var(--color-border)]">
                          {graph.nodes.map((node) => (
                            <tr key={node.id}>
                              <td className="py-3 pr-3">
                                <strong>{node.name}</strong>
                                <div className="text-xs text-[var(--color-text-secondary)]">
                                  {node.node_key}
                                </div>
                              </td>
                              <td className="py-3 pr-3 capitalize">{display(node.node_type)}</td>
                              <td className="py-3">
                                {graph.transitions
                                  .filter((edge) => edge.from_node_id === node.id)
                                  .map(
                                    (edge) =>
                                      `${graph.nodes.find((item) => item.id === edge.to_node_id)?.name ?? "Step"}${edge.label ? ` (${edge.label})` : ""}`,
                                  )
                                  .join(", ") || "—"}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    ) : (
                      <p className="py-5 text-sm text-[var(--color-text-secondary)]">
                        Add a start step, work steps, an end step, and connect them.
                      </p>
                    )}
                  </div>
                </>
              )}
            </section>
          </div>
        </div>
      )}

      {activeTab === "approvals" && (
        <section className={`${panel} space-y-4 overflow-x-auto`}>
          <h2 className="text-lg font-semibold">Approval inbox</h2>
          {approvals.length ? (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                <tr>
                  <th className="py-2 pr-3">Request</th>
                  <th className="py-2 pr-3">Stage</th>
                  <th className="py-2 pr-3">Amount</th>
                  <th className="py-2 pr-3">Due</th>
                  <th className="py-2">Decision</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {approvals.map((approval) => (
                  <tr key={approval.id}>
                    <td className="max-w-sm py-3 pr-3">
                      <strong>{approval.title}</strong>
                      <div className="text-xs text-[var(--color-text-secondary)]">
                        {approval.description ?? `Execution ${approval.execution_id.slice(0, 12)}`}
                      </div>
                      <label className="mt-2 block text-xs">
                        Decision note
                        <input
                          value={decisionReason[approval.id] ?? ""}
                          onChange={(event) =>
                            setDecisionReason({
                              ...decisionReason,
                              [approval.id]: event.target.value,
                            })
                          }
                          className={field}
                        />
                      </label>
                    </td>
                    <td className="py-3 pr-3">
                      {approval.stage} · {display(approval.strategy)}
                    </td>
                    <td className="py-3 pr-3">
                      {approval.amount ? `${approval.currency ?? ""} ${approval.amount}` : "—"}
                    </td>
                    <td className="py-3 pr-3">
                      {approval.due_at ? formatDate(approval.due_at) : "—"}
                    </td>
                    <td className="py-3">
                      <div className="flex flex-wrap gap-2">
                        {canApprove && (
                          <>
                            <Button
                              size="sm"
                              disabled={busy}
                              onClick={() => void decide(approval, "approve")}
                            >
                              Approve
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busy}
                              onClick={() => void decide(approval, "request-changes")}
                            >
                              Request changes
                            </Button>
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busy}
                              onClick={() => void decide(approval, "reject")}
                            >
                              Reject
                            </Button>
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="py-7 text-center text-sm text-[var(--color-text-secondary)]">
              You have no pending approvals.
            </p>
          )}
        </section>
      )}

      {activeTab === "executions" && (
        <div className="space-y-5">
          <section className={`${panel} space-y-3`}>
            <h2 className="text-lg font-semibold">Start a workflow</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Execution starts from an active workflow version. Provide the input object the
              workflow steps expect.
            </p>
            <label className="block text-sm">
              Context JSON
              <textarea
                rows={4}
                value={executionContext}
                onChange={(event) => setExecutionContext(event.target.value)}
                className={`${field} font-mono text-xs`}
              />
            </label>
            <div className="flex flex-wrap gap-2">
              {definitions
                .filter((item) => activeVersion(item))
                .map((definition) => (
                  <Button
                    key={definition.id}
                    disabled={busy || !canExecute}
                    onClick={() => void startExecution(definition)}
                  >
                    Start {definition.name}
                  </Button>
                ))}
              {!definitions.some((item) => activeVersion(item)) && (
                <p className="text-sm text-[var(--color-text-secondary)]">
                  No active workflow versions are available.
                </p>
              )}
            </div>
          </section>
          <section className={`${panel} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Execution history</h2>
            {executions.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Execution</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Current step</th>
                    <th className="py-2 pr-3">Created</th>
                    <th className="py-2">Controls</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {executions.map((item) => (
                    <tr key={item.id}>
                      <td className="py-3 pr-3">
                        <button
                          className="font-mono text-xs underline"
                          onClick={() => setSelectedExecution(item.id)}
                        >
                          {item.id.slice(0, 16)}
                        </button>
                        {selectedExecution === item.id && item.error_message && (
                          <p className="mt-1 max-w-xs text-xs text-red-700">{item.error_message}</p>
                        )}
                      </td>
                      <td className="py-3 pr-3 capitalize">{display(item.status)}</td>
                      <td className="py-3 pr-3">{item.current_node_ids.join(", ") || "—"}</td>
                      <td className="py-3 pr-3">{formatDate(item.created_at)}</td>
                      <td className="py-3">
                        <div className="flex gap-2">
                          {canExecute && item.status === "running" && (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busy}
                              onClick={() => void executionAction(item, "pause")}
                            >
                              Pause
                            </Button>
                          )}
                          {canExecute && item.status === "paused" && (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busy}
                              onClick={() => void executionAction(item, "resume")}
                            >
                              Resume
                            </Button>
                          )}
                          {canExecute &&
                            [
                              "running",
                              "paused",
                              "pending",
                              "awaiting_task",
                              "awaiting_approval",
                            ].includes(item.status) && (
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={busy}
                                onClick={() => void executionAction(item, "cancel")}
                              >
                                Cancel
                              </Button>
                            )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-7 text-center text-sm text-[var(--color-text-secondary)]">
                No executions yet.
              </p>
            )}
          </section>
        </div>
      )}

      {activeTab === "tasks" && (
        <section className={`${panel} overflow-x-auto`}>
          <h2 className="mb-3 text-lg font-semibold">My workflow tasks</h2>
          {tasks.length ? (
            <table className="w-full text-left text-sm">
              <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                <tr>
                  <th className="py-2 pr-3">Task</th>
                  <th className="py-2 pr-3">Priority</th>
                  <th className="py-2 pr-3">Due</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2">Complete</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {tasks.map((task) => (
                  <tr
                    key={task.id}
                    id={`workflow-task-${task.id}`}
                    tabIndex={-1}
                    aria-current={requestedTaskId === task.id ? "true" : undefined}
                    className={
                      requestedTaskId === task.id ? "bg-[var(--color-surface-subtle)]" : ""
                    }
                  >
                    <td className="max-w-md py-3 pr-3">
                      <strong>{task.title}</strong>
                      <div className="text-xs text-[var(--color-text-secondary)]">
                        {task.description ??
                          `${task.node_key} · execution ${task.execution_id.slice(0, 12)}`}
                      </div>
                    </td>
                    <td className="py-3 pr-3 capitalize">{task.priority}</td>
                    <td className="py-3 pr-3">{task.due_at ? formatDate(task.due_at) : "—"}</td>
                    <td className="py-3 pr-3 capitalize">{display(task.status)}</td>
                    <td className="py-3">
                      <div className="flex gap-2">
                        {canManage && !["completed", "cancelled"].includes(task.status) && (
                          <>
                            <Button
                              size="sm"
                              disabled={busy}
                              onClick={() => void completeTask(task, "completed")}
                            >
                              Complete
                            </Button>
                            {task.priority === "urgent" || task.status === "waiting" ? (
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={busy}
                                onClick={() => void completeTask(task, "escalated")}
                              >
                                Escalate
                              </Button>
                            ) : null}
                          </>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="py-7 text-center text-sm text-[var(--color-text-secondary)]">
              No workflow tasks are assigned to you.
            </p>
          )}
        </section>
      )}
    </PageFrame>
  );
}
