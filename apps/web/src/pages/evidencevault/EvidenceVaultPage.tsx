import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { useAuth } from "@/contexts/useAuth";
import { apiClient } from "@/lib/api";
import { formatDate } from "@/lib/format";

type RecordItem = {
  id: string;
  source_module: string;
  source_entity_type: string;
  source_entity_id: string;
  document_id: string | null;
  evidence_type: string;
  category: string;
  status: string;
  title: string | null;
  description: string | null;
  financial_period: string | null;
  current_version_number: number;
  registered_at: string;
};
type EvidenceVersion = {
  id: string;
  evidence_record_id: string;
  version_number: number;
  version_type: string;
  document_id: string;
  checksum_sha256: string;
  change_summary: string | null;
  file_size_bytes: number | null;
  mime_type: string | null;
  registered_at: string;
};
type Collection = {
  id: string;
  name: string;
  description: string | null;
  collection_type: string;
  created_at: string;
};
type CollectionItem = {
  id: string;
  evidence_record_id: string;
  evidence_version_id: string | null;
  annotation: string | null;
  added_at: string;
};
type RetentionPolicy = {
  id: string;
  evidence_category: string;
  retention_days: number;
  legal_hold_exempt: boolean;
  version_number: number;
  is_active: boolean;
  description: string | null;
};
type LegalHold = {
  id: string;
  name: string;
  reason: string;
  scope_definition: Record<string, unknown>;
  status: string;
  starts_at: string;
  ends_at: string | null;
  created_at: string;
};
type AuditEvent = {
  id: string;
  actor_user_id: string | null;
  actor_type: string;
  action: string;
  resource_type: string;
  resource_id: string;
  outcome: string;
  reason_code: string | null;
  occurred_at: string;
};
type EvidenceExport = {
  id: string;
  name: string;
  export_type: string;
  status: string;
  manifest_checksum: string | null;
  file_size_bytes: number | null;
  error_message: string | null;
  created_at: string;
  expires_at: string | null;
};
type Overview = {
  total_evidence?: number;
  by_status?: Record<string, number>;
  by_category?: Record<string, number>;
  verification?: Record<string, number>;
  active_legal_holds?: number;
  active_retention_policies?: number;
  [key: string]: unknown;
};
type Tab = "overview" | "records" | "collections" | "verification" | "governance" | "audit_exports";

const base = "/evidencevault";
const card =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
const input =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const categories = [
  "financial_document",
  "procurement_record",
  "delivery_evidence",
  "payment_evidence",
  "banking_record",
  "identity_evidence",
  "approval_record",
  "investigation_record",
  "communication_record",
  "system_generated_record",
  "other",
];
const modules = [
  "documenthub",
  "truthocr",
  "entitylink",
  "purchaseverify",
  "deliveryproof",
  "paymatch",
  "discrepancyiq",
  "workflowflow",
  "external",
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
const humanize = (value: string) => value.replaceAll("_", " ");

export function EvidenceVaultPage() {
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>("overview");
  const [overview, setOverview] = useState<Overview | null>(null);
  const [records, setRecords] = useState<RecordItem[]>([]);
  const [collections, setCollections] = useState<Collection[]>([]);
  const [policies, setPolicies] = useState<RetentionPolicy[]>([]);
  const [holds, setHolds] = useState<LegalHold[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [exports, setExports] = useState<EvidenceExport[]>([]);
  const [selectedId, setSelectedId] = useState("");
  const [versions, setVersions] = useState<EvidenceVersion[]>([]);
  const [provenance, setProvenance] = useState<Record<string, unknown> | null>(null);
  const [verification, setVerification] = useState<Record<string, unknown> | null>(null);
  const [collectionItems, setCollectionItems] = useState<CollectionItem[]>([]);
  const [selectedCollection, setSelectedCollection] = useState("");
  const [selectedVersion, setSelectedVersion] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [sourceFilter, setSourceFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [recordForm, setRecordForm] = useState({
    source_module: "documenthub",
    source_entity_type: "document",
    source_entity_id: "",
    document_id: "",
    evidence_type: "document",
    category: "financial_document",
    title: "",
    description: "",
    financial_period: "",
  });
  const [collectionForm, setCollectionForm] = useState({
    name: "",
    description: "",
    collection_type: "manual",
  });
  const [collectionAnnotation, setCollectionAnnotation] = useState("");
  const [policyForm, setPolicyForm] = useState({
    evidence_category: "financial_document",
    retention_days: "2555",
    description: "",
    legal_hold_exempt: true,
  });
  const [holdForm, setHoldForm] = useState({
    name: "",
    reason: "",
    scope_definition: '{"all_evidence":true}',
  });
  const [exportForm, setExportForm] = useState({
    name: "",
    description: "",
    export_type: "json_manifest",
    scope_definition: '{"all_records":true}',
  });
  const [chainId, setChainId] = useState("");
  const [chainResult, setChainResult] = useState<Record<string, unknown> | null>(null);

  const canRead = capabilities.has("evidence.read");
  const canRegister = capabilities.has("evidence.register");
  const canManage = capabilities.has("evidence.manage");
  const canVerify = capabilities.has("evidence.verify");
  const canExport = capabilities.has("evidence.export");
  const canRetentionRead = capabilities.has("retention.read");
  const canRetentionManage = capabilities.has("retention.manage");
  const canHoldRead = capabilities.has("legal_hold.read");
  const canHoldManage = capabilities.has("legal_hold.manage");
  const canAuditRead = capabilities.has("audit.read");
  const canAuditManage = capabilities.has("audit.manage");
  const selected = records.find((record) => record.id === selectedId) ?? null;

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    if (!canRead && !canRetentionRead && !canHoldRead && !canExport && !canAuditRead) {
      setError("Your organization role does not include EvidenceVault read access.");
      setLoading(false);
      return;
    }
    const [
      overviewResult,
      recordResult,
      collectionResult,
      policyResult,
      holdResult,
      eventResult,
      exportResult,
    ] = await Promise.allSettled([
      canRead
        ? apiClient.get<Overview>(`${base}/dashboard/overview`)
        : Promise.reject(new Error("Capability unavailable")),
      canRead
        ? apiClient.get<RecordItem[]>(`${base}/records?limit=200&offset=0`)
        : Promise.reject(new Error("Capability unavailable")),
      canRead
        ? apiClient.get<Collection[]>(`${base}/collections?limit=100&offset=0`)
        : Promise.reject(new Error("Capability unavailable")),
      canRetentionRead
        ? apiClient.get<RetentionPolicy[]>(
            `${base}/governance/retention-policies?limit=100&offset=0`,
          )
        : Promise.reject(new Error("Capability unavailable")),
      canHoldRead
        ? apiClient.get<LegalHold[]>(`${base}/governance/legal-holds?limit=100&offset=0`)
        : Promise.reject(new Error("Capability unavailable")),
      canAuditRead
        ? apiClient.get<AuditEvent[]>(
            `${base}/audit/events?limit=100&offset=0&source_module=evidencevault`,
          )
        : Promise.reject(new Error("Capability unavailable")),
      canExport
        ? apiClient.get<EvidenceExport[]>(`${base}/exports?limit=100&offset=0`)
        : Promise.reject(new Error("Capability unavailable")),
    ]);
    if (overviewResult.status === "fulfilled") setOverview(overviewResult.value.data);
    else setOverview(null);
    if (recordResult.status === "fulfilled") {
      setRecords(recordResult.value.data);
      setSelectedId((current) =>
        current && recordResult.value.data.some((record) => record.id === current)
          ? current
          : (recordResult.value.data[0]?.id ?? ""),
      );
    } else setRecords([]);
    if (collectionResult.status === "fulfilled") setCollections(collectionResult.value.data);
    else setCollections([]);
    if (policyResult.status === "fulfilled") setPolicies(policyResult.value.data);
    else setPolicies([]);
    if (holdResult.status === "fulfilled") setHolds(holdResult.value.data);
    else setHolds([]);
    if (eventResult.status === "fulfilled") setEvents(eventResult.value.data);
    else setEvents([]);
    if (exportResult.status === "fulfilled") setExports(exportResult.value.data);
    else setExports([]);
    const results = [
      overviewResult,
      recordResult,
      collectionResult,
      policyResult,
      holdResult,
      eventResult,
      exportResult,
    ];
    if (results.every((result) => result.status === "rejected"))
      setError("EvidenceVault data could not be loaded. Check your API and organization session.");
    else if (results.some((result) => result.status === "rejected"))
      setNotice(
        "Some EvidenceVault areas are unavailable for this role; permitted areas are shown.",
      );
    setLoading(false);
  }, [canRead, canRetentionRead, canHoldRead, canExport, canAuditRead]);

  const loadRecordDetail = useCallback(
    async (recordId: string) => {
      if (!recordId || !canRead) return;
      const [versionResult, provenanceResult, verificationResult] = await Promise.allSettled([
        apiClient.get<EvidenceVersion[]>(`${base}/versions/${recordId}`),
        apiClient.get<Record<string, unknown>>(`${base}/records/${recordId}/provenance`),
        apiClient.get<Record<string, unknown>>(`${base}/verification/status/${recordId}`),
      ]);
      const nextVersions = versionResult.status === "fulfilled" ? versionResult.value.data : [];
      setVersions(nextVersions);
      setSelectedVersion((current) =>
        current && nextVersions.some((version) => version.id === current)
          ? current
          : (nextVersions[0]?.id ?? ""),
      );
      setProvenance(provenanceResult.status === "fulfilled" ? provenanceResult.value.data : null);
      setVerification(
        verificationResult.status === "fulfilled" ? verificationResult.value.data : null,
      );
    },
    [canRead],
  );

  useEffect(() => {
    if (!capabilitiesLoading) void load();
  }, [capabilitiesLoading, load]);
  useEffect(() => {
    if (selectedId) void loadRecordDetail(selectedId);
  }, [selectedId, loadRecordDetail]);
  useEffect(() => {
    if (!selectedCollection || !canRead) {
      setCollectionItems([]);
      return;
    }
    void apiClient
      .get<CollectionItem[]>(`${base}/collections/${selectedCollection}/items`)
      .then((result) => setCollectionItems(result.data))
      .catch(() => setCollectionItems([]));
  }, [selectedCollection, canRead]);

  const filteredRecords = useMemo(
    () =>
      records.filter(
        (record) =>
          (!statusFilter || record.status === statusFilter) &&
          (!categoryFilter || record.category === categoryFilter) &&
          (!sourceFilter || record.source_module === sourceFilter),
      ),
    [records, statusFilter, categoryFilter, sourceFilter],
  );
  const metric = (title: string, value: string | number) => (
    <article className={card}>
      <p className="text-sm text-[var(--color-text-secondary)]">{title}</p>
      <p className="mt-2 text-2xl font-bold">{value}</p>
    </article>
  );

  async function runAction(action: () => Promise<unknown>, message: string, refresh = true) {
    setBusy(true);
    setError(null);
    setNotice(null);
    try {
      await action();
      setNotice(message);
      if (refresh) await load();
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function registerRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<RecordItem>(`${base}/records`, {
        source_module: recordForm.source_module,
        source_entity_type: recordForm.source_entity_type.trim(),
        source_entity_id: recordForm.source_entity_id.trim(),
        document_id: recordForm.document_id.trim() || null,
        evidence_type: recordForm.evidence_type,
        category: recordForm.category,
        title: recordForm.title || null,
        description: recordForm.description || null,
        financial_period: recordForm.financial_period || null,
      });
      setNotice("Evidence record registered.");
      await load();
      setSelectedId(result.data.id);
      setTab("records");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function createCollection(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await runAction(async () => {
      const result = await apiClient.post<Collection>(`${base}/collections`, {
        name: collectionForm.name,
        description: collectionForm.description || null,
        collection_type: collectionForm.collection_type,
        metadata: null,
      });
      setSelectedCollection(result.data.id);
      setCollectionForm({ name: "", description: "", collection_type: "manual" });
    }, "Evidence collection created.");
  }
  async function addToCollection() {
    if (!selected || !selectedCollection) return;
    await runAction(
      () =>
        apiClient.post(`${base}/collections/${selectedCollection}/items`, {
          evidence_record_id: selected.id,
          evidence_version_id: selectedVersion || null,
          annotation: collectionAnnotation || null,
        }),
      "Evidence added to collection.",
      false,
    );
    const result = await apiClient.get<CollectionItem[]>(
      `${base}/collections/${selectedCollection}/items`,
    );
    setCollectionItems(result.data);
    setCollectionAnnotation("");
  }
  async function createPolicy(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await runAction(
      () =>
        apiClient.post(`${base}/governance/retention-policies`, {
          evidence_category: policyForm.evidence_category,
          retention_days: Number(policyForm.retention_days),
          legal_hold_exempt: policyForm.legal_hold_exempt,
          applies_to_all_sources: true,
          description: policyForm.description || null,
          source_modules: null,
        }),
      "Retention policy saved.",
    );
  }
  async function createHold(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const scope = JSON.parse(holdForm.scope_definition) as Record<string, unknown>;
      await apiClient.post(`${base}/governance/legal-holds`, {
        name: holdForm.name,
        reason: holdForm.reason,
        scope_definition: scope,
      });
      setNotice("Legal hold request created.");
      setHoldForm({ name: "", reason: "", scope_definition: '{"all_evidence":true}' });
      await load();
    } catch (cause) {
      setError(
        cause instanceof SyntaxError ? "Scope definition must be valid JSON." : errorMessage(cause),
      );
    } finally {
      setBusy(false);
    }
  }
  async function createExport(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const scope = JSON.parse(exportForm.scope_definition) as Record<string, unknown>;
      await apiClient.post(`${base}/exports`, {
        name: exportForm.name,
        description: exportForm.description || null,
        export_type: exportForm.export_type,
        scope_definition: scope,
      });
      setNotice("Evidence export request queued.");
      setExportForm({
        name: "",
        description: "",
        export_type: "json_manifest",
        scope_definition: '{"all_records":true}',
      });
      await load();
    } catch (cause) {
      setError(
        cause instanceof SyntaxError ? "Export scope must be valid JSON." : errorMessage(cause),
      );
    } finally {
      setBusy(false);
    }
  }
  async function verifyEvidence(type: "integrity" | "human") {
    if (!selectedVersion) return;
    const payload =
      type === "integrity"
        ? { evidence_version_id: selectedVersion }
        : {
            evidence_version_id: selectedVersion,
            notes: "Human review recorded from EvidenceVault.",
          };
    await runAction(
      async () => {
        const result = await apiClient.post<Record<string, unknown>>(
          `${base}/verification/${type}`,
          payload,
        );
        setVerification(result.data);
      },
      type === "integrity" ? "Integrity check recorded." : "Human verification recorded.",
      false,
    );
    if (selectedId) await loadRecordDetail(selectedId);
  }
  async function verifyChain(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const result = await apiClient.post<Record<string, unknown>>(
        `${base}/audit/chains/${chainId}/verify`,
        {},
      );
      setChainResult(result.data);
      setNotice("Audit chain verification completed.");
    } catch (cause) {
      setError(errorMessage(cause));
    } finally {
      setBusy(false);
    }
  }
  async function holdAction(hold: LegalHold, action: "activate" | "reject" | "release") {
    if (action === "activate")
      return runAction(
        () =>
          apiClient.post(
            `${base}/governance/legal-holds/${hold.id}/activate?approver_user_id=${user?.id ?? ""}`,
            {},
          ),
        "Legal hold activated.",
      );
    if (action === "reject")
      return runAction(
        () =>
          apiClient.post(
            `${base}/governance/legal-holds/${hold.id}/reject?reason=Reviewed%20in%20EvidenceVault`,
            {},
          ),
        "Legal hold request rejected.",
      );
    return runAction(
      () =>
        apiClient.post(
          `${base}/governance/legal-holds/${hold.id}/release?releaser_user_id=${user?.id ?? ""}&reason=Release%20reviewed`,
          {},
        ),
      "Legal hold released.",
    );
  }

  if (capabilitiesLoading || loading)
    return (
      <PageFrame
        title="EvidenceVault"
        description="Preserve evidence provenance, integrity, collections, and governance."
      >
        <LoadingState />
      </PageFrame>
    );
  if (error && !records.length && !collections.length && !policies.length && !events.length)
    return (
      <PageFrame
        title="EvidenceVault"
        description="Preserve evidence provenance, integrity, collections, and governance."
      >
        <ErrorState
          title="EvidenceVault unavailable"
          description={error}
          onRetry={() => void load()}
        />
      </PageFrame>
    );

  return (
    <PageFrame
      title="EvidenceVault"
      description="Preserve evidence provenance, integrity, collections, and governance."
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
        aria-label="EvidenceVault sections"
        className="flex flex-wrap gap-2 border-b border-[var(--color-border)] pb-3"
      >
        {(
          [
            "overview",
            "records",
            "collections",
            "verification",
            "governance",
            "audit_exports",
          ] as const
        ).map((item) => (
          <Button
            key={item}
            size="sm"
            variant={tab === item ? "primary" : "outline"}
            onClick={() => setTab(item)}
          >
            {item === "overview"
              ? "Overview"
              : item === "records"
                ? `Evidence records (${records.length})`
                : item === "collections"
                  ? `Collections (${collections.length})`
                  : item === "verification"
                    ? "Verification"
                    : item === "governance"
                      ? "Governance"
                      : "Audit & exports"}
          </Button>
        ))}
      </nav>

      {tab === "overview" && (
        <div className="space-y-5">
          <section className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {metric("Evidence records", Number(overview?.total_evidence ?? records.length))}
            {metric("Collections", collections.length)}
            {metric(
              "Active holds",
              Number(
                overview?.active_legal_holds ??
                  holds.filter((hold) => hold.status === "active").length,
              ),
            )}
            {metric(
              "Retention policies",
              Number(
                overview?.active_retention_policies ??
                  policies.filter((policy) => policy.is_active).length,
              ),
            )}
          </section>
          <section className="grid gap-5 xl:grid-cols-2">
            <div className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Recently registered evidence</h2>
              {records.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Evidence</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {records.slice(0, 8).map((record) => (
                      <tr key={record.id}>
                        <td className="py-3 pr-3">
                          <button
                            className="font-medium underline"
                            onClick={() => {
                              setSelectedId(record.id);
                              setTab("records");
                            }}
                          >
                            {record.title ?? record.id.slice(0, 12)}
                          </button>
                          <div className="text-xs text-[var(--color-text-secondary)]">
                            {record.source_module} · v{record.current_version_number}
                          </div>
                        </td>
                        <td className="py-3 pr-3 capitalize">{humanize(record.category)}</td>
                        <td className="py-3 capitalize">{humanize(record.status)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No evidence records are registered.
                </p>
              )}
            </div>
            <div className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Verification results</h2>
              {verification ? (
                <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-3 text-xs">
                  {JSON.stringify(verification, null, 2)}
                </pre>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  Select an evidence record to inspect its verification status.
                </p>
              )}
              <div className="mt-4 flex gap-2">
                <Button variant="outline" onClick={() => setTab("verification")}>
                  Open verification
                </Button>
                <Button variant="outline" onClick={() => setTab("governance")}>
                  Open governance
                </Button>
              </div>
            </div>
          </section>
        </div>
      )}

      {tab === "records" && (
        <div className="space-y-5">
          <section className={`${card} grid gap-4 sm:grid-cols-2 xl:grid-cols-4`}>
            <label className="block text-sm">
              Status
              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value)}
                className={input}
              >
                <option value="">All statuses</option>
                {[
                  "registered",
                  "available",
                  "processing",
                  "verified",
                  "restricted",
                  "under_legal_hold",
                  "archived",
                  "expired",
                  "quarantined",
                  "unavailable",
                ].map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Category
              <select
                value={categoryFilter}
                onChange={(event) => setCategoryFilter(event.target.value)}
                className={input}
              >
                <option value="">All categories</option>
                {categories.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Source module
              <select
                value={sourceFilter}
                onChange={(event) => setSourceFilter(event.target.value)}
                className={input}
              >
                <option value="">All modules</option>
                {modules.map((value) => (
                  <option key={value}>{value}</option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Selected evidence
              <select
                value={selectedId}
                onChange={(event) => setSelectedId(event.target.value)}
                className={input}
              >
                <option value="">Select record</option>
                {filteredRecords.map((record) => (
                  <option key={record.id} value={record.id}>
                    {record.title ?? record.id.slice(0, 12)} · {humanize(record.status)}
                  </option>
                ))}
              </select>
            </label>
          </section>
          <section className="grid gap-5 xl:grid-cols-[minmax(0,1.5fr)_minmax(300px,0.8fr)]">
            <div className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Evidence register</h2>
              {filteredRecords.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Evidence</th>
                      <th className="py-2 pr-3">Source</th>
                      <th className="py-2 pr-3">Category</th>
                      <th className="py-2 pr-3">Version</th>
                      <th className="py-2">Status</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {filteredRecords.map((record) => (
                      <tr
                        key={record.id}
                        onClick={() => setSelectedId(record.id)}
                        className={`cursor-pointer ${selectedId === record.id ? "bg-[var(--color-verified-surface)]" : ""}`}
                      >
                        <td className="max-w-xs py-3 pr-3">
                          <strong>{record.title ?? record.id.slice(0, 12)}</strong>
                          <div className="truncate text-xs text-[var(--color-text-secondary)]">
                            {record.description ?? record.id}
                          </div>
                        </td>
                        <td className="py-3 pr-3">
                          {record.source_module}
                          <div className="text-xs text-[var(--color-text-secondary)]">
                            {record.source_entity_type}
                          </div>
                        </td>
                        <td className="py-3 pr-3 capitalize">{humanize(record.category)}</td>
                        <td className="py-3 pr-3">v{record.current_version_number}</td>
                        <td className="py-3 capitalize">{humanize(record.status)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-7 text-center text-sm text-[var(--color-text-secondary)]">
                  No records match those filters.
                </p>
              )}
            </div>
            <form onSubmit={(event) => void registerRecord(event)} className={`${card} space-y-3`}>
              <h2 className="text-lg font-semibold">Register evidence</h2>
              <p className="text-xs text-[var(--color-text-secondary)]">
                Link a source entity and optional DocumentHub document; this registers provenance
                metadata without uploading a file.
              </p>
              <label className="block text-sm">
                Source module
                <select
                  value={recordForm.source_module}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, source_module: event.target.value })
                  }
                  className={input}
                >
                  {modules.map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Source entity type
                <input
                  required
                  maxLength={64}
                  value={recordForm.source_entity_type}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, source_entity_type: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Source entity ID
                <input
                  required
                  value={recordForm.source_entity_id}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, source_entity_id: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Document ID (optional)
                <input
                  value={recordForm.document_id}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, document_id: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Evidence type
                <select
                  value={recordForm.evidence_type}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, evidence_type: event.target.value })
                  }
                  className={input}
                >
                  {[
                    "document",
                    "extraction",
                    "transaction",
                    "communication",
                    "system_record",
                    "other",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Category
                <select
                  value={recordForm.category}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, category: event.target.value })
                  }
                  className={input}
                >
                  {categories.map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Title
                <input
                  maxLength={512}
                  value={recordForm.title}
                  onChange={(event) => setRecordForm({ ...recordForm, title: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Description
                <textarea
                  rows={2}
                  maxLength={2000}
                  value={recordForm.description}
                  onChange={(event) =>
                    setRecordForm({ ...recordForm, description: event.target.value })
                  }
                  className={input}
                />
              </label>
              <Button type="submit" disabled={busy || !canRegister}>
                Register record
              </Button>
            </form>
          </section>
          {selected && (
            <section className={`${card} space-y-4`}>
              <div>
                <h2 className="text-lg font-semibold">{selected.title ?? selected.id}</h2>
                <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
                  {selected.description ??
                    `${selected.source_module} · ${selected.source_entity_type} · ${selected.source_entity_id}`}
                </p>
              </div>
              <div className="grid gap-5 lg:grid-cols-3">
                <div>
                  <h3 className="mb-2 font-semibold">Versions & checksums</h3>
                  <label className="block text-sm">
                    Version
                    <select
                      value={selectedVersion}
                      onChange={(event) => setSelectedVersion(event.target.value)}
                      className={input}
                    >
                      <option value="">No version available</option>
                      {versions.map((item) => (
                        <option key={item.id} value={item.id}>
                          v{item.version_number} · {item.version_type}
                        </option>
                      ))}
                    </select>
                  </label>
                  {versions.map((item) => (
                    <p
                      key={item.id}
                      className="mt-2 break-all text-xs text-[var(--color-text-secondary)]"
                    >
                      v{item.version_number}: {item.checksum_sha256}
                    </p>
                  ))}
                </div>
                <div>
                  <h3 className="mb-2 font-semibold">Provenance trace</h3>
                  {provenance ? (
                    <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-3 text-xs">
                      {JSON.stringify(provenance, null, 2)}
                    </pre>
                  ) : (
                    <p className="text-sm text-[var(--color-text-secondary)]">
                      Provenance details are unavailable.
                    </p>
                  )}
                </div>
                <div>
                  <h3 className="mb-2 font-semibold">Verification</h3>
                  {verification ? (
                    <pre className="max-h-48 overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-3 text-xs">
                      {JSON.stringify(verification, null, 2)}
                    </pre>
                  ) : (
                    <p className="text-sm text-[var(--color-text-secondary)]">
                      No verification status returned.
                    </p>
                  )}
                  <div className="mt-3 flex flex-wrap gap-2">
                    {canVerify && (
                      <>
                        <Button
                          size="sm"
                          disabled={busy || !selectedVersion}
                          onClick={() => void verifyEvidence("integrity")}
                        >
                          Verify integrity
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={busy || !selectedVersion}
                          onClick={() => void verifyEvidence("human")}
                        >
                          Record human review
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              </div>
            </section>
          )}
        </div>
      )}

      {tab === "collections" && (
        <div className="grid gap-5 xl:grid-cols-2">
          <form onSubmit={(event) => void createCollection(event)} className={`${card} space-y-3`}>
            <h2 className="text-lg font-semibold">Create evidence collection</h2>
            <label className="block text-sm">
              Name
              <input
                required
                maxLength={255}
                value={collectionForm.name}
                onChange={(event) =>
                  setCollectionForm({ ...collectionForm, name: event.target.value })
                }
                className={input}
              />
            </label>
            <label className="block text-sm">
              Type
              <select
                value={collectionForm.collection_type}
                onChange={(event) =>
                  setCollectionForm({ ...collectionForm, collection_type: event.target.value })
                }
                className={input}
              >
                {["manual", "investigation", "dispute", "audit", "export", "legal_hold"].map(
                  (value) => (
                    <option key={value}>{value}</option>
                  ),
                )}
              </select>
            </label>
            <label className="block text-sm">
              Description
              <textarea
                rows={2}
                value={collectionForm.description}
                onChange={(event) =>
                  setCollectionForm({ ...collectionForm, description: event.target.value })
                }
                className={input}
              />
            </label>
            <Button type="submit" disabled={busy || !canManage}>
              Create collection
            </Button>
          </form>
          <section className={`${card} space-y-3`}>
            <h2 className="text-lg font-semibold">Collection contents</h2>
            <label className="block text-sm">
              Collection
              <select
                value={selectedCollection}
                onChange={(event) => setSelectedCollection(event.target.value)}
                className={input}
              >
                <option value="">Select collection</option>
                {collections.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name} · {humanize(item.collection_type)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Evidence record
              <select
                value={selectedId}
                onChange={(event) => setSelectedId(event.target.value)}
                className={input}
              >
                <option value="">Select evidence</option>
                {records.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.title ?? item.id.slice(0, 12)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Annotation
              <input
                value={collectionAnnotation}
                onChange={(event) => setCollectionAnnotation(event.target.value)}
                className={input}
              />
            </label>
            <Button
              disabled={busy || !canManage || !selectedCollection || !selectedId}
              onClick={() => void addToCollection()}
            >
              Add selected evidence
            </Button>
            {collectionItems.length ? (
              <ul className="divide-y divide-[var(--color-border)]">
                {collectionItems.map((item) => (
                  <li key={item.id} className="py-2 text-sm">
                    <span className="font-mono text-xs">{item.evidence_record_id}</span>
                    {item.annotation && (
                      <p className="text-xs text-[var(--color-text-secondary)]">
                        {item.annotation}
                      </p>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-[var(--color-text-secondary)]">
                Choose a collection to view its contents.
              </p>
            )}
          </section>
          <section className={`${card} overflow-x-auto xl:col-span-2`}>
            <h2 className="mb-3 text-lg font-semibold">Collections</h2>
            {collections.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Name</th>
                    <th className="py-2 pr-3">Type</th>
                    <th className="py-2 pr-3">Description</th>
                    <th className="py-2">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {collections.map((item) => (
                    <tr
                      key={item.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedCollection(item.id)}
                    >
                      <td className="py-3 pr-3 font-medium">{item.name}</td>
                      <td className="py-3 pr-3 capitalize">{humanize(item.collection_type)}</td>
                      <td className="py-3 pr-3">{item.description ?? "—"}</td>
                      <td className="py-3">{formatDate(item.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-6 text-sm text-[var(--color-text-secondary)]">No collections yet.</p>
            )}
          </section>
        </div>
      )}

      {tab === "verification" && (
        <div className="space-y-5">
          <section className={`${card} grid gap-4 sm:grid-cols-2`}>
            <label className="block text-sm">
              Evidence record
              <select
                value={selectedId}
                onChange={(event) => setSelectedId(event.target.value)}
                className={input}
              >
                <option value="">Select record</option>
                {records.map((record) => (
                  <option key={record.id} value={record.id}>
                    {record.title ?? record.id.slice(0, 12)}
                  </option>
                ))}
              </select>
            </label>
            <label className="block text-sm">
              Evidence version
              <select
                value={selectedVersion}
                onChange={(event) => setSelectedVersion(event.target.value)}
                className={input}
              >
                <option value="">Select version</option>
                {versions.map((item) => (
                  <option key={item.id} value={item.id}>
                    v{item.version_number} · {item.version_type} ·{" "}
                    {item.checksum_sha256.slice(0, 12)}
                  </option>
                ))}
              </select>
            </label>
          </section>
          <section className={`${card} space-y-3`}>
            <h2 className="text-lg font-semibold">Integrity and review</h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              Integrity verification recalculates the version checksum. Human review records an
              auditable verification decision.
            </p>
            <div className="flex flex-wrap gap-2">
              {canVerify && (
                <>
                  <Button
                    disabled={busy || !selectedVersion}
                    onClick={() => void verifyEvidence("integrity")}
                  >
                    Verify checksum integrity
                  </Button>
                  <Button
                    variant="outline"
                    disabled={busy || !selectedVersion}
                    onClick={() => void verifyEvidence("human")}
                  >
                    Record human verification
                  </Button>
                </>
              )}
              {selected && (
                <Button variant="outline" onClick={() => void loadRecordDetail(selected.id)}>
                  Refresh verification status
                </Button>
              )}
            </div>
            {verification && (
              <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-words rounded bg-[var(--color-canvas)] p-4 text-xs">
                {JSON.stringify(verification, null, 2)}
              </pre>
            )}
          </section>
        </div>
      )}

      {tab === "governance" && (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-2">
            <form onSubmit={(event) => void createPolicy(event)} className={`${card} space-y-3`}>
              <h2 className="text-lg font-semibold">Retention policies</h2>
              <label className="block text-sm">
                Evidence category
                <select
                  value={policyForm.evidence_category}
                  onChange={(event) =>
                    setPolicyForm({ ...policyForm, evidence_category: event.target.value })
                  }
                  className={input}
                >
                  {categories.map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Retention days
                <input
                  required
                  type="number"
                  min="1"
                  value={policyForm.retention_days}
                  onChange={(event) =>
                    setPolicyForm({ ...policyForm, retention_days: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Description
                <input
                  value={policyForm.description}
                  onChange={(event) =>
                    setPolicyForm({ ...policyForm, description: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={policyForm.legal_hold_exempt}
                  onChange={(event) =>
                    setPolicyForm({ ...policyForm, legal_hold_exempt: event.target.checked })
                  }
                />
                Exempt records on legal hold
              </label>
              <Button type="submit" disabled={busy || !canRetentionManage}>
                Create policy
              </Button>
              {policies.length > 0 && (
                <ul className="mt-3 divide-y divide-[var(--color-border)]">
                  {policies.map((policy) => (
                    <li key={policy.id} className="py-2 text-sm">
                      <strong>{humanize(policy.evidence_category)}</strong> ·{" "}
                      {policy.retention_days} days · v{policy.version_number} ·{" "}
                      {policy.is_active ? "Active" : "Inactive"}
                    </li>
                  ))}
                </ul>
              )}
            </form>
            <form onSubmit={(event) => void createHold(event)} className={`${card} space-y-3`}>
              <h2 className="text-lg font-semibold">Request legal hold</h2>
              <label className="block text-sm">
                Hold name
                <input
                  required
                  maxLength={255}
                  value={holdForm.name}
                  onChange={(event) => setHoldForm({ ...holdForm, name: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Reason
                <textarea
                  required
                  rows={2}
                  value={holdForm.reason}
                  onChange={(event) => setHoldForm({ ...holdForm, reason: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Scope definition JSON
                <textarea
                  required
                  rows={3}
                  value={holdForm.scope_definition}
                  onChange={(event) =>
                    setHoldForm({ ...holdForm, scope_definition: event.target.value })
                  }
                  className={`${input} font-mono text-xs`}
                />
              </label>
              <Button type="submit" disabled={busy || !canHoldManage}>
                Submit legal hold request
              </Button>
            </form>
          </div>
          <section className={`${card} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Legal holds</h2>
            {holds.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Hold</th>
                    <th className="py-2 pr-3">Reason</th>
                    <th className="py-2 pr-3">Status</th>
                    <th className="py-2 pr-3">Requested</th>
                    <th className="py-2">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {holds.map((hold) => (
                    <tr key={hold.id}>
                      <td className="py-3 pr-3 font-medium">{hold.name}</td>
                      <td className="max-w-sm py-3 pr-3">{hold.reason}</td>
                      <td className="py-3 pr-3 capitalize">{humanize(hold.status)}</td>
                      <td className="py-3 pr-3">{formatDate(hold.created_at)}</td>
                      <td className="py-3">
                        <div className="flex flex-wrap gap-2">
                          {canHoldManage && hold.status === "pending" && (
                            <>
                              <Button
                                size="sm"
                                disabled={busy || !user?.id}
                                onClick={() => void holdAction(hold, "activate")}
                              >
                                Approve & activate
                              </Button>
                              <Button
                                size="sm"
                                variant="outline"
                                disabled={busy}
                                onClick={() => void holdAction(hold, "reject")}
                              >
                                Reject
                              </Button>
                            </>
                          )}
                          {canHoldManage && hold.status === "active" && (
                            <Button
                              size="sm"
                              variant="outline"
                              disabled={busy || !user?.id}
                              onClick={() => void holdAction(hold, "release")}
                            >
                              Release
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                No legal holds are recorded.
              </p>
            )}
          </section>
        </div>
      )}

      {tab === "audit_exports" && (
        <div className="space-y-5">
          <div className="grid gap-5 xl:grid-cols-2">
            <form onSubmit={(event) => void createExport(event)} className={`${card} space-y-3`}>
              <h2 className="text-lg font-semibold">Create evidence export</h2>
              <label className="block text-sm">
                Export name
                <input
                  required
                  maxLength={255}
                  value={exportForm.name}
                  onChange={(event) => setExportForm({ ...exportForm, name: event.target.value })}
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Format
                <select
                  value={exportForm.export_type}
                  onChange={(event) =>
                    setExportForm({ ...exportForm, export_type: event.target.value })
                  }
                  className={input}
                >
                  {[
                    "zip_archive",
                    "pdf_report",
                    "csv_index",
                    "json_manifest",
                    "source_documents",
                  ].map((value) => (
                    <option key={value}>{value}</option>
                  ))}
                </select>
              </label>
              <label className="block text-sm">
                Description
                <input
                  value={exportForm.description}
                  onChange={(event) =>
                    setExportForm({ ...exportForm, description: event.target.value })
                  }
                  className={input}
                />
              </label>
              <label className="block text-sm">
                Scope JSON
                <textarea
                  rows={3}
                  value={exportForm.scope_definition}
                  onChange={(event) =>
                    setExportForm({ ...exportForm, scope_definition: event.target.value })
                  }
                  className={`${input} font-mono text-xs`}
                />
              </label>
              <Button type="submit" disabled={busy || !canExport}>
                Queue export
              </Button>
            </form>
            <section className={`${card} overflow-x-auto`}>
              <h2 className="mb-3 text-lg font-semibold">Export requests</h2>
              {exports.length ? (
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                    <tr>
                      <th className="py-2 pr-3">Export</th>
                      <th className="py-2 pr-3">Type / status</th>
                      <th className="py-2">Integrity</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--color-border)]">
                    {exports.map((item) => (
                      <tr key={item.id}>
                        <td className="py-3 pr-3">
                          <strong>{item.name}</strong>
                          <div className="font-mono text-xs">{item.id.slice(0, 12)}</div>
                        </td>
                        <td className="py-3 pr-3">
                          {item.export_type}
                          <div className="capitalize">{humanize(item.status)}</div>
                        </td>
                        <td className="py-3">
                          {canExport && (
                            <div className="flex gap-2">
                              <Button
                                size="sm"
                                disabled={
                                  busy || !["requested", "queued", "failed"].includes(item.status)
                                }
                                onClick={() =>
                                  void runAction(
                                    () => apiClient.post(`${base}/exports/${item.id}/generate`, {}),
                                    "Export generation requested.",
                                  )
                                }
                              >
                                Generate
                              </Button>
                              {item.status === "completed" && (
                                <Button
                                  size="sm"
                                  variant="outline"
                                  disabled={busy}
                                  onClick={() =>
                                    void runAction(
                                      () => apiClient.post(`${base}/exports/${item.id}/verify`, {}),
                                      "Export manifest verified.",
                                    )
                                  }
                                >
                                  Verify
                                </Button>
                              )}
                            </div>
                          )}
                          {item.error_message && (
                            <p className="mt-1 text-xs text-red-700">{item.error_message}</p>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              ) : (
                <p className="py-6 text-sm text-[var(--color-text-secondary)]">
                  No export requests.
                </p>
              )}
            </section>
          </div>
          <section className={`${card} overflow-x-auto`}>
            <h2 className="mb-3 text-lg font-semibold">Evidence audit events</h2>
            {events.length ? (
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-3">Time</th>
                    <th className="py-2 pr-3">Action</th>
                    <th className="py-2 pr-3">Resource</th>
                    <th className="py-2 pr-3">Outcome</th>
                    <th className="py-2">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {events.map((item) => (
                    <tr key={item.id}>
                      <td className="py-3 pr-3">{formatDate(item.occurred_at)}</td>
                      <td className="py-3 pr-3">{item.action}</td>
                      <td className="py-3 pr-3">
                        {item.resource_type}
                        <div className="font-mono text-xs">{item.resource_id}</div>
                      </td>
                      <td className="py-3 pr-3 capitalize">{item.outcome}</td>
                      <td className="py-3">{item.reason_code ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="py-5 text-sm text-[var(--color-text-secondary)]">
                Audit log is empty or audit.read is not granted.
              </p>
            )}
            {canAuditRead && (
              <form
                onSubmit={(event) => void verifyChain(event)}
                className="mt-5 flex flex-wrap items-end gap-3 border-t border-[var(--color-border)] pt-4"
              >
                <label className="min-w-64 flex-1 text-sm">
                  Verify audit chain by ID
                  <input
                    required
                    value={chainId}
                    onChange={(event) => setChainId(event.target.value)}
                    className={input}
                  />
                </label>
                <Button type="submit" variant="outline" disabled={busy}>
                  Verify chain
                </Button>
                {canAuditManage && (
                  <p className="w-full text-xs text-[var(--color-text-secondary)]">
                    Checkpoints can be created through the audit API when a chain ID is known.
                  </p>
                )}
              </form>
            )}
            {chainResult && (
              <pre className="mt-3 overflow-auto rounded bg-[var(--color-canvas)] p-3 text-xs">
                {JSON.stringify(chainResult, null, 2)}
              </pre>
            )}
          </section>
        </div>
      )}
    </PageFrame>
  );
}
