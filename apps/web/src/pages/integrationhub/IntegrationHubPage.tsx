import { useCallback, useEffect, useState, type FormEvent } from "react";
import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { useOrganization } from "@/contexts/useOrganization";
import { apiClient } from "@/lib/api";
import { useParams } from "react-router";

type Definition = { id: string; name: string; provider_id: string };
type Provider = {
  id: string;
  name: string;
  display_name: string;
  description?: string | null;
  documentation_url?: string | null;
  sandbox_available?: boolean;
  known_restrictions?: string | null;
};
type Connection = {
  id: string;
  definition_id: string;
  name: string;
  status: string;
  sync_enabled: boolean;
  last_sync_at?: string | null;
  last_sync_status?: string | null;
  last_sync_record_count: number;
};
type Mapping = {
  id: string;
  source_resource_type: string;
  source_field_path: string;
  target_entity_type: string;
  target_field_path: string;
  direction: string;
};
type Job = {
  id: string;
  name: string;
  job_type: string;
  resource_types: string[];
  enabled: boolean;
};
type Execution = {
  id: string;
  status: string;
  records_created: number;
  records_updated: number;
  records_failed: number;
  started_at?: string | null;
};
type Tab = "connections" | "mappings" | "sync";
const panel = "rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const input =
  "mt-1 block w-full rounded-md border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const err = (e: unknown) =>
  (e as { response?: { data?: { detail?: string } } })?.response?.data?.detail ??
  (e instanceof Error ? e.message : "Request failed.");
declare global {
  interface Window {
    Plaid?: {
      create: (options: {
        token: string;
        onSuccess: (publicToken: string) => void;
        onExit: () => void;
      }) => { open: () => void };
    };
  }
}
async function loadPlaidLink(
  token: string,
  onSuccess: (publicToken: string) => Promise<void>,
  onExit: () => void,
) {
  if (!window.Plaid) {
    await new Promise<void>((resolve, reject) => {
      const existing = document.querySelector<HTMLScriptElement>(
        'script[data-integrationhub-plaid="true"]',
      );
      const script = existing ?? document.createElement("script");
      script.src = "https://cdn.plaid.com/link/v2/stable/link-initialize.js";
      script.async = true;
      script.dataset.integrationhubPlaid = "true";
      script.onload = () => resolve();
      script.onerror = () =>
        reject(new Error("Plaid Link could not load. Check your network and refresh."));
      if (!existing) document.head.appendChild(script);
    });
  }
  if (!window.Plaid) throw new Error("Plaid Link did not initialize.");
  window.Plaid.create({
    token,
    onSuccess: (publicToken) => {
      void onSuccess(publicToken);
    },
    onExit,
  }).open();
}
const providerSetup: Record<string, string> = {
  plaid:
    "INVOICETRUTH_INTEGRATION_PLAID_ENABLED, INVOICETRUTH_PLAID_CLIENT_ID, INVOICETRUTH_PLAID_SECRET",
  quickbooks:
    "INVOICETRUTH_INTEGRATION_QUICKBOOKS_ENABLED, INVOICETRUTH_QUICKBOOKS_CLIENT_ID, INVOICETRUTH_QUICKBOOKS_CLIENT_SECRET",
  xero: "INVOICETRUTH_INTEGRATION_XERO_ENABLED, INVOICETRUTH_XERO_CLIENT_ID, INVOICETRUTH_XERO_CLIENT_SECRET",
  stripe: "INVOICETRUTH_INTEGRATION_STRIPE_ENABLED; enter sk_test_… on the connection",
  razorpay:
    "INVOICETRUTH_INTEGRATION_RAZORPAY_ENABLED=true; enter rzp_test credentials on the connection",
};

export function IntegrationHubPage() {
  const { orgSlug = "" } = useParams();
  const { activeOrganization } = useOrganization();
  const { capabilities, loading: checking } = useOrganizationCapabilities();
  const org = activeOrganization?.id ?? "";
  const root = `/organizations/${org}/integrationhub`;
  const canRead = capabilities.has("integration.read") || capabilities.has("integration.manage");
  const canManage = capabilities.has("integration.manage");
  const [tab, setTab] = useState<Tab>("connections");
  const [providers, setProviders] = useState<Provider[]>([]);
  const [definitions, setDefinitions] = useState<Definition[]>([]);
  const [connections, setConnections] = useState<Connection[]>([]);
  const [selected, setSelected] = useState("");
  const [mappings, setMappings] = useState<Mapping[]>([]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [runs, setRuns] = useState<Execution[]>([]);
  const [definition, setDefinition] = useState("");
  const [name, setName] = useState("");
  const [map, setMap] = useState({
    resource: "invoices",
    source: "invoice_number",
    entity: "invoice",
    target: "number",
  });
  const [job, setJob] = useState({ name: "Invoice sync", resource: "invoices" });
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [apiKey, setApiKey] = useState("");
  const load = useCallback(async () => {
    if (!org || !canRead) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError("");
    try {
      const [p, d, c] = await Promise.all([
        apiClient.get<Provider[]>(`${root}/providers`),
        apiClient.get<Definition[]>(`${root}/definitions`),
        apiClient.get<Connection[]>(`${root}/connections`),
      ]);
      setProviders(p.data);
      setDefinitions(d.data);
      setConnections(c.data);
      setSelected((old) => (c.data.some((x) => x.id === old) ? old : (c.data[0]?.id ?? "")));
    } catch (e) {
      setError(err(e));
    } finally {
      setLoading(false);
    }
  }, [org, canRead, root]);
  useEffect(() => {
    if (!checking) void load();
  }, [checking, load]);
  useEffect(() => {
    setApiKey("");
  }, [selected]);
  const loadDetail = useCallback(async () => {
    if (!selected) {
      setMappings([]);
      setJobs([]);
      setRuns([]);
      return;
    }
    const results = await Promise.allSettled([
      apiClient.get<Mapping[]>(`${root}/connections/${selected}/mappings`),
      apiClient.get<Job[]>(`${root}/connections/${selected}/sync/jobs`),
      apiClient.get<Execution[]>(`${root}/connections/${selected}/sync/executions?limit=20`),
    ]);
    setMappings(results[0].status === "fulfilled" ? results[0].value.data : []);
    setJobs(results[1].status === "fulfilled" ? results[1].value.data : []);
    setRuns(results[2].status === "fulfilled" ? results[2].value.data : []);
  }, [root, selected]);
  useEffect(() => {
    void loadDetail();
  }, [loadDetail]);
  async function action(fn: () => Promise<unknown>, text: string) {
    setBusy(true);
    setError("");
    try {
      await fn();
      setNotice(text);
      await load();
      await loadDetail();
    } catch (e) {
      setError(err(e));
    } finally {
      setBusy(false);
    }
  }
  function createConnection(e: FormEvent) {
    e.preventDefault();
    void action(async () => {
      await apiClient.post(`${root}/connections`, {
        definition_id: definition,
        name,
        sync_strategy: "incremental",
        sync_interval_minutes: 60,
      });
      setName("");
    }, "Connection created.");
  }
  function createMapping(e: FormEvent) {
    e.preventDefault();
    void action(
      () =>
        apiClient.post(`${root}/connections/${selected}/mappings`, {
          mapping_type: "field",
          source_resource_type: map.resource,
          source_field_path: map.source,
          target_entity_type: map.entity,
          target_field_path: map.target,
          transform_type: "direct",
          direction: "pull",
        }),
      "Mapping saved.",
    );
  }
  function createJob(e: FormEvent) {
    e.preventDefault();
    void action(
      () =>
        apiClient.post(`${root}/connections/${selected}/sync/jobs`, {
          name: job.name,
          job_type: "incremental",
          resource_types: [job.resource],
        }),
      "Sync job created.",
    );
  }
  if (checking || loading)
    return (
      <PageFrame title="IntegrationHub">
        <LoadingState />
      </PageFrame>
    );
  if (!canRead)
    return (
      <PageFrame title="IntegrationHub">
        <ErrorState
          title="Access unavailable"
          description="Your organization role does not include integration.read or integration.manage."
        />
      </PageFrame>
    );
  const providerName = (id: string) => {
    const d = definitions.find((x) => x.id === id);
    return providers.find((x) => x.id === d?.provider_id)?.display_name ?? d?.name ?? "Provider";
  };
  const active = connections.find((x) => x.id === selected);
  const activeDefinition = active
    ? definitions.find((x) => x.id === active.definition_id)
    : undefined;
  const activeProvider = activeDefinition
    ? providers.find((x) => x.id === activeDefinition.provider_id)
    : undefined;
  async function connectOAuth() {
    if (!active || !org) return;
    if (activeProvider?.name === "xero" && window.location.hostname === "127.0.0.1") {
      setError(
        "Xero's local OAuth callback must use localhost. Open and sign in to InvoiceTruth at http://localhost:5173, then start authorization again.",
      );
      return;
    }
    setBusy(true);
    setError("");
    try {
      const redirectUri = `${window.location.origin}/integrations/oauth/callback`;
      const response = await apiClient.post<{
        authorization_url: string;
        state: string;
        code_verifier?: string | null;
      }>(`${root}/connections/${active.id}/oauth/authorize`, { redirect_uri: redirectUri });
      sessionStorage.setItem(
        `integration-oauth:${response.data.state}`,
        JSON.stringify({
          organizationId: org,
          connectionId: active.id,
          redirectUri,
          codeVerifier: response.data.code_verifier,
          returnPath: `/t/${orgSlug}/integrations`,
        }),
      );
      window.location.assign(response.data.authorization_url);
    } catch (e) {
      setError(err(e));
      setBusy(false);
    }
  }
  async function connectPlaid() {
    if (!active || !org) return;
    setBusy(true);
    setError("");
    try {
      const response = await apiClient.post<{ link_token: string; state: string }>(
        `${root}/connections/${active.id}/plaid/link-token`,
        {},
      );
      sessionStorage.setItem(`integration-plaid:${response.data.state}`, active.id);
      await loadPlaidLink(
        response.data.link_token,
        async (publicToken) => {
          try {
            await apiClient.post(`${root}/connections/${active.id}/plaid/exchange`, {
              public_token: publicToken,
              state: response.data.state,
            });
            setNotice("Plaid Sandbox connected.");
            await load();
          } catch (e) {
            setError(err(e));
          } finally {
            sessionStorage.removeItem(`integration-plaid:${response.data.state}`);
            setBusy(false);
          }
        },
        () => {
          sessionStorage.removeItem(`integration-plaid:${response.data.state}`);
          setBusy(false);
        },
      );
    } catch (e) {
      setError(err(e));
      setBusy(false);
    }
  }
  function saveApiKey(e: FormEvent) {
    e.preventDefault();
    if (!active || !apiKey) return;
    void action(async () => {
      await apiClient.post(`${root}/connections/${active.id}/credentials/api-key`, {
        api_key: apiKey,
      });
      setApiKey("");
    }, "Test credentials verified and stored encrypted.");
  }
  const tabButton = (key: Tab, label: string) => (
    <button
      key={key}
      onClick={() => setTab(key)}
      className={`rounded-md px-4 py-2 text-sm font-semibold ${tab === key ? "bg-[var(--color-primary)] text-white" : "border border-[var(--color-border)]"}`}
    >
      {label}
    </button>
  );
  return (
    <PageFrame
      title="IntegrationHub"
      description="Manage provider connections, field mappings, and synchronization activity."
    >
      <p className="mb-4 rounded-lg border border-[var(--color-border)] bg-[var(--color-canvas)] p-3 text-sm text-[var(--color-text-secondary)]">
        InvoiceTruth Local Demo works offline with generated sample data and no credentials. Its
        records are synthetic; other providers require their own free sandbox or test credentials.
      </p>
      {error && (
        <p
          role="alert"
          className="mb-4 rounded border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          {error}
        </p>
      )}
      {notice && (
        <p className="mb-4 rounded border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-800">
          {notice}
        </p>
      )}
      <nav className="mb-5 flex gap-2">
        {tabButton("connections", "Connections")}
        {tabButton("mappings", "Field mappings")}
        {tabButton("sync", "Sync jobs")}
      </nav>
      {tab === "connections" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <section className={panel}>
            <h2 className="mb-4 text-lg font-semibold">Connections</h2>
            {connections.length ? (
              connections.map((c) => (
                <button
                  key={c.id}
                  onClick={() => setSelected(c.id)}
                  className={`mb-2 block w-full rounded-lg border p-4 text-left ${c.id === selected ? "border-[var(--color-primary)]" : "border-[var(--color-border)]"}`}
                >
                  <span className="flex justify-between">
                    <strong>{c.name}</strong>
                    <span className="capitalize">{c.status.replaceAll("_", " ")}</span>
                  </span>
                  <span className="mt-1 block text-sm text-[var(--color-text-secondary)]">
                    {providerName(c.definition_id)} ·{" "}
                    {c.last_sync_at ? new Date(c.last_sync_at).toLocaleString() : "Never synced"}
                  </span>
                </button>
              ))
            ) : (
              <p>No provider connections yet.</p>
            )}
          </section>
          {canManage && (
            <form className={panel} onSubmit={createConnection}>
              <h2 className="mb-4 text-lg font-semibold">Add a connection</h2>
              <label className="block text-sm">
                Provider definition
                <select
                  className={input}
                  required
                  value={definition}
                  onChange={(e) => setDefinition(e.target.value)}
                >
                  <option value="">Choose a definition</option>
                  {definitions.map((d) => (
                    <option key={d.id} value={d.id}>
                      {providerName(d.id)} — {d.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="mt-3 block text-sm">
                Connection name
                <input
                  className={input}
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
              <Button className="mt-4" disabled={busy || !definitions.length}>
                Create connection
              </Button>
            </form>
          )}
          <section className={`${panel} xl:col-span-2`}>
            <h2 className="mb-2 text-lg font-semibold">Free sandbox and test providers</h2>
            <p className="mb-4 text-sm text-[var(--color-text-secondary)]">
              QuickBooks, Xero, and Plaid need free developer app credentials in the backend
              environment. Stripe and Razorpay test keys are entered on each connection and
              encrypted by the API. Restart the API and worker after enabling a provider.
            </p>
            <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
              {providers
                .filter((provider) => provider.name !== "invoicetruth_demo")
                .map((provider) => (
                  <article
                    key={provider.id}
                    className="rounded-lg border border-[var(--color-border)] p-4"
                  >
                    <div className="flex items-start justify-between gap-2">
                      <h3 className="font-semibold">{provider.display_name}</h3>
                      {provider.documentation_url && (
                        <a
                          className="text-sm underline"
                          href={provider.documentation_url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          Setup ↗
                        </a>
                      )}
                    </div>
                    <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
                      {provider.description}
                    </p>
                    <p className="mt-3 text-xs">
                      <b>Setup</b>
                      <br />
                      <code className="break-words">
                        {providerSetup[provider.name] ?? "See backend .env.example"}
                      </code>
                    </p>
                    <p className="mt-2 text-xs text-[var(--color-text-secondary)]">
                      {provider.known_restrictions}
                    </p>
                  </article>
                ))}
            </div>
          </section>
          {active && (
            <section className={`${panel} xl:col-span-2`}>
              <h2 className="mb-3 text-lg font-semibold">Connection health</h2>
              <div className="grid gap-3 sm:grid-cols-4">
                <p>
                  <small>Status</small>
                  <br />
                  <b className="capitalize">{active.status}</b>
                </p>
                <p>
                  <small>Sync enabled</small>
                  <br />
                  <b>{active.sync_enabled ? "Yes" : "No"}</b>
                </p>
                <p>
                  <small>Last result</small>
                  <br />
                  <b>{active.last_sync_status ?? "Never"}</b>
                </p>
                <p>
                  <small>Records last sync</small>
                  <br />
                  <b>{active.last_sync_record_count}</b>
                </p>
              </div>
            </section>
          )}
          {active && canManage && activeProvider && (
            <section className={`${panel} xl:col-span-2`}>
              <h2 className="mb-2 text-lg font-semibold">Connect {activeProvider.display_name}</h2>
              <p className="mb-4 text-sm text-[var(--color-text-secondary)]">
                Provider credentials stay encrypted on the server. Use sandbox or test mode only.
              </p>
              {activeProvider.name === "plaid" && (
                <Button disabled={busy} onClick={() => void connectPlaid()}>
                  {busy ? "Opening Plaid Link…" : "Connect with Plaid Link"}
                </Button>
              )}
              {["quickbooks", "xero"].includes(activeProvider.name) && (
                <Button disabled={busy} onClick={() => void connectOAuth()}>
                  {busy ? "Starting authorization…" : `Authorize ${activeProvider.display_name}`}
                </Button>
              )}
              {["stripe", "razorpay"].includes(activeProvider.name) && (
                <form className="max-w-xl" onSubmit={saveApiKey}>
                  <label className="block text-sm">
                    Test API credentials
                    <input
                      className={input}
                      type="password"
                      autoComplete="new-password"
                      required
                      value={apiKey}
                      onChange={(e) => setApiKey(e.target.value)}
                      placeholder={
                        activeProvider.name === "stripe"
                          ? "sk_test_…"
                          : "rzp_test_key_id:key_secret"
                      }
                    />
                  </label>
                  <p className="mt-2 text-xs text-[var(--color-text-secondary)]">
                    Razorpay format: test key ID, a colon, then test key secret. The secret is sent
                    over the authenticated API and encrypted before storage.
                  </p>
                  <Button className="mt-3" disabled={busy || !apiKey}>
                    {busy ? "Verifying…" : "Verify and save test credentials"}
                  </Button>
                </form>
              )}
            </section>
          )}
        </div>
      )}
      {tab === "mappings" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <section className={panel}>
            <h2 className="mb-3 text-lg font-semibold">Connection</h2>
            <select
              className={input}
              value={selected}
              onChange={(e) => setSelected(e.target.value)}
            >
              <option value="">Select connection</option>
              {connections.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.name}
                </option>
              ))}
            </select>
            {canManage && selected && (
              <form className="mt-5 space-y-3" onSubmit={createMapping}>
                <h3 className="font-semibold">Add mapping</h3>
                {(
                  [
                    ["Resource", "resource"],
                    ["Source field", "source"],
                    ["Target entity", "entity"],
                    ["Target field", "target"],
                  ] as const
                ).map(([label, key]) => (
                  <label className="block text-sm" key={key}>
                    {label}
                    <input
                      className={input}
                      value={map[key]}
                      required
                      onChange={(e) => setMap({ ...map, [key]: e.target.value })}
                    />
                  </label>
                ))}
                <Button disabled={busy}>Save mapping</Button>
              </form>
            )}
          </section>
          <section className={panel}>
            <h2 className="mb-4 text-lg font-semibold">Configured mappings</h2>
            {mappings.length ? (
              <div className="space-y-2">
                {mappings.map((m) => (
                  <div key={m.id} className="rounded border border-[var(--color-border)] p-3">
                    <b>{m.source_resource_type}</b> · {m.source_field_path} → {m.target_entity_type}
                    .{m.target_field_path}{" "}
                    <span className="text-xs capitalize">({m.direction})</span>
                  </div>
                ))}
              </div>
            ) : (
              <p>No field mappings for this connection.</p>
            )}
          </section>
        </div>
      )}
      {tab === "sync" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <section className={panel}>
            <label className="block text-sm">
              Connection
              <select
                className={input}
                value={selected}
                onChange={(e) => setSelected(e.target.value)}
              >
                <option value="">Select connection</option>
                {connections.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
            {canManage && selected && (
              <>
                <form className="mt-5 grid gap-3" onSubmit={createJob}>
                  <h2 className="text-lg font-semibold">Create sync job</h2>
                  <label className="text-sm">
                    Job name
                    <input
                      className={input}
                      required
                      value={job.name}
                      onChange={(e) => setJob({ ...job, name: e.target.value })}
                    />
                  </label>
                  <label className="text-sm">
                    Resource type
                    <input
                      className={input}
                      required
                      value={job.resource}
                      onChange={(e) => setJob({ ...job, resource: e.target.value })}
                    />
                  </label>
                  <Button disabled={busy}>Save job</Button>
                </form>
                <div className="mt-5 space-y-2">
                  {jobs.map((j) => (
                    <div
                      key={j.id}
                      className="flex items-center justify-between gap-3 rounded border border-[var(--color-border)] p-3"
                    >
                      <span>
                        <b>{j.name}</b>
                        <small className="block capitalize">
                          {j.job_type} · {j.resource_types.join(", ")}
                        </small>
                      </span>
                      <Button
                        disabled={busy || active?.status !== "connected"}
                        onClick={() =>
                          void action(
                            () =>
                              apiClient.post(`${root}/connections/${selected}/sync/trigger`, {
                                job_id: j.id,
                                job_type: "manual",
                                resource_types: j.resource_types,
                              }),
                            "Sync request accepted.",
                          )
                        }
                      >
                        Run now
                      </Button>
                    </div>
                  ))}
                </div>
                {jobs.length === 0 && <p className="mt-3">No sync jobs configured.</p>}
              </>
            )}
          </section>
          <section className={panel}>
            <h2 className="mb-4 text-lg font-semibold">Recent executions</h2>
            {runs.length ? (
              runs.map((r) => (
                <div key={r.id} className="mb-2 rounded border border-[var(--color-border)] p-3">
                  <b className="capitalize">{r.status}</b>
                  <span className="float-right text-xs">
                    {r.started_at ? new Date(r.started_at).toLocaleString() : "Queued"}
                  </span>
                  <p className="text-sm">
                    {r.records_created} created · {r.records_updated} updated · {r.records_failed}{" "}
                    failed
                  </p>
                </div>
              ))
            ) : (
              <p>No sync runs yet.</p>
            )}
            <p className="mt-4 rounded bg-[var(--color-canvas)] p-3 text-xs text-[var(--color-text-secondary)]">
              Run the worker from the backend folder with{" "}
              <code>python -m invoicetruth.workers.integrationhub</code>. Provider adapters use free
              sandbox or test credentials from your local environment; no paid queue service is
              used.
            </p>
          </section>
        </div>
      )}
    </PageFrame>
  );
}
