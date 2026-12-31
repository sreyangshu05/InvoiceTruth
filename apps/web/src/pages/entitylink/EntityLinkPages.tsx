import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { Button } from "@/components/ui/Button";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { apiClient } from "@/lib/api";

type Entity = {
  id: string;
  legal_name: string;
  normalized_legal_name: string;
  status: string;
  verification_status: string;
  data_quality_score: number | null;
  roles: string[];
  created_at: string;
  updated_at: string;
};
type EntityList = { items: Entity[]; total: number; limit: number; offset: number };
type Candidate = {
  id: string;
  document_id: string;
  candidate_role: string;
  raw_name: string | null;
  raw_address: string | null;
  raw_tax_id: string | null;
  raw_email: string | null;
  raw_phone: string | null;
  source_page: number | null;
  source_snippet: string | null;
  extraction_confidence: number | null;
  match_status: string;
  match_candidate_id: string | null;
  proposed_entity_id: string | null;
  composite_score: number | null;
  match_category: string | null;
};
type CandidateList = { items: Candidate[]; total: number; limit: number; offset: number };
type MatchResult = {
  match_candidate_id: string | null;
  best_entity_id: string | null;
  best_entity_name: string | null;
  composite_score: number;
  match_category: string;
  suggested_action: string;
  explanation: string;
};

const inputClass =
  "mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2";
const cardClass =
  "rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5";
function message(cause: unknown, fallback: string) {
  return cause instanceof Error ? cause.message : fallback;
}

export function EntityDirectoryPage() {
  const { orgSlug = "" } = useParams();
  const navigate = useNavigate();
  const { capabilities, loading: capsLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<EntityList | null>(null);
  const [query, setQuery] = useState("");
  const [name, setName] = useState("");
  const [role, setRole] = useState("supplier");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canEdit = capabilities.has("document.ocr");
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = query.trim()
        ? await apiClient.post<EntityList>("/entitylink/search", {
            query: query.trim(),
            limit: 100,
            offset: 0,
          })
        : await apiClient.get<EntityList>("/entitylink/entities?limit=100&offset=0");
      setData(response.data);
    } catch (cause) {
      setError(message(cause, "Could not load entities."));
    } finally {
      setLoading(false);
    }
  }, [query]);
  useEffect(() => {
    void load();
  }, [load]);
  const create = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setError(null);
    try {
      const response = await apiClient.post<Entity>("/entitylink/entities", {
        legal_name: name.trim(),
        roles: [role],
      });
      navigate(`/t/${orgSlug}/entities/${response.data.id}`);
    } catch (cause) {
      setError(message(cause, "Could not create the entity."));
    } finally {
      setSaving(false);
    }
  };
  if (loading && !data) return <LoadingState label="Loading entities" />;
  if (error && !data)
    return (
      <ErrorState title="EntityLink unavailable" description={error} onRetry={() => void load()} />
    );
  return (
    <PageFrame
      breadcrumb={[{ label: "Workspace", to: `/t/${orgSlug}/dashboard` }, { label: "EntityLink" }]}
      title="EntityLink"
      description="Maintain your organization’s trusted business directory and review identity matches found in documents."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <div className="mb-5 flex flex-wrap gap-3">
        <Link to={`/t/${orgSlug}/entities/review`}>
          <Button variant="outline">Review identity candidates</Button>
        </Link>
        <label className="min-w-64 flex-1 text-sm">
          Search entities
          <input
            aria-label="Search entities"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Name, alias, or identifier"
            className={inputClass}
          />
        </label>
      </div>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,2fr)_minmax(260px,1fr)]">
        <section className={cardClass} aria-label="Entity directory">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="text-lg font-semibold">Entities</h2>
            <span className="text-sm text-[var(--color-text-secondary)]">
              {data?.total ?? 0} records
            </span>
          </div>
          {data?.items.length ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-[var(--color-border)] text-xs uppercase">
                  <tr>
                    <th className="py-2 pr-4">Legal name</th>
                    <th className="py-2 pr-4">Role</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2">Verification</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {data.items.map((entity) => (
                    <tr key={entity.id}>
                      <td className="py-3 pr-4 font-medium">
                        <Link
                          className="text-[var(--color-link)] underline"
                          to={`/t/${orgSlug}/entities/${entity.id}`}
                        >
                          {entity.legal_name}
                        </Link>
                      </td>
                      <td className="py-3 pr-4 capitalize">{entity.roles.join(", ") || "—"}</td>
                      <td className="py-3 pr-4 capitalize">{entity.status.replaceAll("_", " ")}</td>
                      <td className="py-3 capitalize">
                        {entity.verification_status.replaceAll("_", " ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="py-8 text-center text-sm text-[var(--color-text-secondary)]">
              {query
                ? "No entities match this search."
                : "No entities yet. Create one to start a trusted directory."}
            </p>
          )}
        </section>
        <form onSubmit={create} className={`${cardClass} h-fit space-y-4`}>
          <div>
            <h2 className="text-lg font-semibold">Add an entity</h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Create a business record for future document matching.
            </p>
          </div>
          <label className="block text-sm">
            Legal name
            <input
              required
              maxLength={255}
              value={name}
              onChange={(event) => setName(event.target.value)}
              className={inputClass}
            />
          </label>
          <label className="block text-sm">
            Primary role
            <select
              value={role}
              onChange={(event) => setRole(event.target.value)}
              className={inputClass}
            >
              <option value="supplier">Supplier</option>
              <option value="customer">Customer</option>
            </select>
          </label>
          <Button type="submit" disabled={saving || capsLoading || !canEdit}>
            {saving ? "Creating…" : "Create entity"}
          </Button>
          {!capsLoading && !canEdit && (
            <p className="text-xs text-[var(--color-text-secondary)]">
              Your role does not have permission to create entities.
            </p>
          )}
        </form>
      </div>
    </PageFrame>
  );
}

export function EntityDetailPage() {
  const { orgSlug = "", entityId = "" } = useParams();
  const { capabilities, loading: capsLoading } = useOrganizationCapabilities();
  const [entity, setEntity] = useState<Entity | null>(null);
  const [name, setName] = useState("");
  const [alias, setAlias] = useState("");
  const [identifierType, setIdentifierType] = useState("tax_id");
  const [identifierValue, setIdentifierValue] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const canEdit = capabilities.has("document.ocr");
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await apiClient.get<Entity>(`/entitylink/entities/${entityId}`);
      setEntity(response.data);
      setName(response.data.legal_name);
    } catch (cause) {
      setError(message(cause, "Could not load this entity."));
    } finally {
      setLoading(false);
    }
  }, [entityId]);
  useEffect(() => {
    void load();
  }, [load]);
  const saveName = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.patch(`/entitylink/entities/${entityId}`, { legal_name: name.trim() });
      await load();
    } catch (cause) {
      setError(message(cause, "Could not update this entity."));
    } finally {
      setBusy(false);
    }
  };
  const addAlias = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`/entitylink/entities/${entityId}/aliases`, [
        { alias: alias.trim(), alias_type: "trading_name" },
      ]);
      setAlias("");
    } catch (cause) {
      setError(message(cause, "Could not add the alias."));
    } finally {
      setBusy(false);
    }
  };
  const addIdentifier = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await apiClient.post(`/entitylink/entities/${entityId}/identifiers`, [
        { identifier_type: identifierType, identifier_value: identifierValue.trim() },
      ]);
      setIdentifierValue("");
    } catch (cause) {
      setError(message(cause, "Could not add the identifier."));
    } finally {
      setBusy(false);
    }
  };
  if (loading) return <LoadingState label="Loading entity" />;
  if (error && !entity)
    return (
      <ErrorState title="Entity unavailable" description={error} onRetry={() => void load()} />
    );
  if (!entity) return null;
  return (
    <PageFrame
      breadcrumb={[
        { label: "EntityLink", to: `/t/${orgSlug}/entities` },
        { label: entity.legal_name },
      ]}
      title={entity.legal_name}
      description="Review and maintain this organization entity record."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      <div className="grid gap-5 lg:grid-cols-2">
        <section className={`${cardClass} space-y-4`}>
          <h2 className="text-lg font-semibold">Entity profile</h2>
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <dt className="text-[var(--color-text-secondary)]">Status</dt>
            <dd className="capitalize">{entity.status.replaceAll("_", " ")}</dd>
            <dt className="text-[var(--color-text-secondary)]">Verification</dt>
            <dd className="capitalize">{entity.verification_status.replaceAll("_", " ")}</dd>
            <dt className="text-[var(--color-text-secondary)]">Roles</dt>
            <dd className="capitalize">{entity.roles.join(", ") || "—"}</dd>
            <dt className="text-[var(--color-text-secondary)]">Data quality</dt>
            <dd>
              {entity.data_quality_score == null
                ? "Not scored"
                : `${Math.round(entity.data_quality_score * 100)}%`}
            </dd>
            <dt className="text-[var(--color-text-secondary)]">Created</dt>
            <dd>{new Date(entity.created_at).toLocaleString()}</dd>
          </dl>
          <form onSubmit={saveName} className="border-t border-[var(--color-border)] pt-4">
            <label className="block text-sm">
              Legal name
              <input
                required
                maxLength={255}
                value={name}
                onChange={(event) => setName(event.target.value)}
                className={inputClass}
              />
            </label>
            <Button className="mt-3" type="submit" disabled={busy || capsLoading || !canEdit}>
              Save legal name
            </Button>
          </form>
        </section>
        <div className="space-y-5">
          <form onSubmit={addAlias} className={`${cardClass} space-y-3`}>
            <h2 className="text-lg font-semibold">Add trading alias</h2>
            <label className="block text-sm">
              Alias
              <input
                required
                value={alias}
                onChange={(event) => setAlias(event.target.value)}
                className={inputClass}
              />
            </label>
            <Button type="submit" disabled={busy || capsLoading || !canEdit}>
              Add alias
            </Button>
          </form>
          <form onSubmit={addIdentifier} className={`${cardClass} space-y-3`}>
            <h2 className="text-lg font-semibold">Add identifier</h2>
            <div className="grid gap-3 sm:grid-cols-2">
              <label className="block text-sm">
                Type
                <select
                  value={identifierType}
                  onChange={(event) => setIdentifierType(event.target.value)}
                  className={inputClass}
                >
                  <option value="tax_id">Tax ID</option>
                  <option value="registration_number">Registration number</option>
                  <option value="external_reference">External reference</option>
                </select>
              </label>
              <label className="block text-sm">
                Value
                <input
                  required
                  value={identifierValue}
                  onChange={(event) => setIdentifierValue(event.target.value)}
                  className={inputClass}
                />
              </label>
            </div>
            <Button type="submit" disabled={busy || capsLoading || !canEdit}>
              Add identifier
            </Button>
          </form>
        </div>
      </div>
    </PageFrame>
  );
}

export function EntityReviewPage() {
  const { orgSlug = "" } = useParams();
  const navigate = useNavigate();
  const { capabilities, loading: capsLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<CandidateList | null>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const canReview = capabilities.has("extraction.correct");
  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await apiClient.get<CandidateList>(
        "/entitylink/candidates?limit=100&offset=0",
      );
      setData(response.data);
    } catch (cause) {
      setError(message(cause, "Could not load identity candidates."));
    } finally {
      setLoading(false);
    }
  }, []);
  useEffect(() => {
    void load();
  }, [load]);
  const runMatch = async (candidate: Candidate) => {
    setBusyId(candidate.id);
    setError(null);
    try {
      await apiClient.post<MatchResult>(`/entitylink/candidates/${candidate.id}/match`, {
        candidate_id: candidate.id,
      });
      await load();
    } catch (cause) {
      setError(message(cause, "Could not match this candidate."));
    } finally {
      setBusyId(null);
    }
  };
  const decide = async (candidate: Candidate, action: "confirm" | "reject" | "mark_uncertain") => {
    if (!candidate.match_candidate_id) return;
    setBusyId(candidate.id);
    setError(null);
    try {
      await apiClient.post("/entitylink/match-decisions", {
        match_candidate_id: candidate.match_candidate_id,
        action,
      });
      await load();
    } catch (cause) {
      setError(message(cause, "Could not save the match decision."));
    } finally {
      setBusyId(null);
    }
  };
  const createEntity = async (candidate: Candidate) => {
    setBusyId(candidate.id);
    setError(null);
    try {
      const response = await apiClient.post<Entity>(
        `/entitylink/candidates/${candidate.id}/create-entity`,
        {},
      );
      navigate(`/t/${orgSlug}/entities/${response.data.id}`);
    } catch (cause) {
      setError(message(cause, "Could not create an entity from this candidate."));
    } finally {
      setBusyId(null);
    }
  };
  if (loading) return <LoadingState label="Loading identity review queue" />;
  if (error && !data)
    return (
      <ErrorState
        title="Review queue unavailable"
        description={error}
        onRetry={() => void load()}
      />
    );
  return (
    <PageFrame
      breadcrumb={[
        { label: "EntityLink", to: `/t/${orgSlug}/entities` },
        { label: "Identity review" },
      ]}
      title="Identity review"
      description="Compare document extracted identities with your entity directory and record a human decision."
    >
      {error && (
        <p role="alert" className="mb-4 rounded bg-[var(--color-blocking-surface)] p-3 text-sm">
          {error}
        </p>
      )}
      {data?.items.length ? (
        <div className="space-y-4">
          {data.items.map((candidate) => (
            <article key={candidate.id} className={cardClass}>
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h2 className="text-lg font-semibold">
                    {candidate.raw_name || "Unnamed identity"}
                  </h2>
                  <p className="text-sm capitalize text-[var(--color-text-secondary)]">
                    {candidate.candidate_role} · {candidate.match_status.replaceAll("_", " ")}
                    {candidate.source_page ? ` · page ${candidate.source_page}` : ""}
                  </p>
                </div>
                <span className="rounded-full bg-[var(--color-surface-subtle)] px-3 py-1 text-xs capitalize">
                  {candidate.match_category?.replaceAll("_", " ") ?? "Not matched"}
                  {candidate.composite_score != null
                    ? ` · ${Math.round(candidate.composite_score * 100)}% score`
                    : ""}
                </span>
              </div>
              <dl className="mt-4 grid gap-2 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-[var(--color-text-secondary)]">Tax ID</dt>
                  <dd>{candidate.raw_tax_id || "—"}</dd>
                </div>
                <div>
                  <dt className="text-[var(--color-text-secondary)]">Email / phone</dt>
                  <dd>
                    {[candidate.raw_email, candidate.raw_phone].filter(Boolean).join(" · ") || "—"}
                  </dd>
                </div>
                <div>
                  <dt className="text-[var(--color-text-secondary)]">Address</dt>
                  <dd>{candidate.raw_address || "—"}</dd>
                </div>
                <div>
                  <dt className="text-[var(--color-text-secondary)]">Extraction confidence</dt>
                  <dd>
                    {candidate.extraction_confidence == null
                      ? "—"
                      : `${Math.round(candidate.extraction_confidence * 100)}%`}
                  </dd>
                </div>
              </dl>
              {candidate.source_snippet && (
                <blockquote className="mt-3 border-l-2 border-[var(--color-border)] pl-3 text-sm text-[var(--color-text-secondary)]">
                  {candidate.source_snippet}
                </blockquote>
              )}
              {candidate.proposed_entity_id && (
                <p className="mt-3 text-sm">
                  Proposed entity:{" "}
                  <Link
                    className="underline"
                    to={`/t/${orgSlug}/entities/${candidate.proposed_entity_id}`}
                  >
                    {candidate.proposed_entity_id}
                  </Link>
                </p>
              )}
              <div className="mt-4 flex flex-wrap gap-2">
                <Button
                  variant="outline"
                  onClick={() => void runMatch(candidate)}
                  disabled={busyId === candidate.id}
                >
                  {busyId === candidate.id ? "Working…" : "Run match"}
                </Button>
                {candidate.match_candidate_id ? (
                  <>
                    <Button
                      onClick={() => void decide(candidate, "confirm")}
                      disabled={busyId === candidate.id || capsLoading || !canReview}
                    >
                      Confirm match
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => void decide(candidate, "reject")}
                      disabled={busyId === candidate.id || capsLoading || !canReview}
                    >
                      Reject
                    </Button>
                    <Button
                      variant="outline"
                      onClick={() => void decide(candidate, "mark_uncertain")}
                      disabled={busyId === candidate.id || capsLoading || !canReview}
                    >
                      Mark uncertain
                    </Button>
                  </>
                ) : (
                  <Button
                    onClick={() => void createEntity(candidate)}
                    disabled={
                      busyId === candidate.id || capsLoading || !capabilities.has("document.ocr")
                    }
                  >
                    Create entity from candidate
                  </Button>
                )}
              </div>
            </article>
          ))}
        </div>
      ) : (
        <section className={`${cardClass} py-10 text-center`}>
          <h2 className="font-semibold">No identity candidates</h2>
          <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
            Candidates appear here after TruthOCR extracts organization identities from documents.
          </p>
        </section>
      )}
    </PageFrame>
  );
}
