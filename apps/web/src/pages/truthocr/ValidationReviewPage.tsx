import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";

import { EmptyState, ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";

interface Finding {
  id?: string;
  rule_code: string;
  severity: "info" | "warning" | "error" | "critical";
  message: string;
  expected: string | null;
  actual: string | null;
  field_references: string[] | null;
  created_at?: string;
}

interface FindingsResponse {
  items: Finding[];
  total: number;
  limit: number;
  offset: number;
}

const severityStyles: Record<Finding["severity"], string> = {
  info: "bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)]",
  warning: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
  error: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
  critical: "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]",
};

export function ValidationReviewPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const [data, setData] = useState<FindingsResponse | null>(null);
  const [severity, setSeverity] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadFindings = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const query = new URLSearchParams({ limit: "200", offset: "0" });
      if (severity) query.set("severity", severity);
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/validation?${query}`, {
        credentials: "include",
      });
      if (!response.ok) {
        if (response.status === 404)
          throw new Error("Validation results are available after TruthOCR completes processing.");
        throw new Error("Could not load validation results.");
      }
      setData((await response.json()) as FindingsResponse);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Could not load validation results.");
    } finally {
      setLoading(false);
    }
  }, [documentId, severity]);

  useEffect(() => {
    void loadFindings();
  }, [loadFindings]);

  if (loading) return <LoadingState label="Loading validation results" />;
  if (error || !data)
    return (
      <ErrorState
        title="Validation unavailable"
        description={error ?? undefined}
        onRetry={() => void loadFindings()}
      />
    );

  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "OCR Processing", to: `/t/${orgSlug}/documents/${documentId}/ocr` },
        { label: "Validation" },
      ]}
      title="Validation Review"
      description="Inspect consistency checks and the findings that need attention."
    >
      <div className="space-y-5">
        <section className="flex flex-wrap items-end justify-between gap-4 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <div>
            <h2 className="text-lg font-semibold">
              {data.total} finding{data.total === 1 ? "" : "s"}
            </h2>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              Validation findings are informational and do not change invoice data.
            </p>
          </div>
          <label className="grid gap-1 text-sm">
            Filter by severity
            <select
              value={severity}
              onChange={(event) => setSeverity(event.target.value)}
              className="min-w-48 rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2"
            >
              <option value="">All severities</option>
              <option value="critical">Critical</option>
              <option value="error">Error</option>
              <option value="warning">Warning</option>
              <option value="info">Info</option>
            </select>
          </label>
        </section>
        {data.items.length === 0 ? (
          <EmptyState
            title="No validation findings"
            description={
              severity
                ? "No findings match this severity."
                : "TruthOCR did not report any validation issues for this document."
            }
          />
        ) : (
          <section className="space-y-3" aria-label="Validation findings">
            {data.items.map((finding, index) => (
              <article
                key={finding.id ?? `${finding.rule_code}-${index}`}
                className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
              >
                <div className="flex flex-wrap items-center gap-3">
                  <span
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold ${severityStyles[finding.severity]}`}
                  >
                    {finding.severity}
                  </span>
                  <code className="text-sm">{finding.rule_code}</code>
                  {finding.created_at && (
                    <time className="ml-auto text-xs text-[var(--color-text-secondary)]">
                      {new Date(finding.created_at).toLocaleString()}
                    </time>
                  )}
                </div>
                <p className="mt-3">{finding.message}</p>
                {(finding.expected || finding.actual) && (
                  <dl className="mt-4 grid gap-3 sm:grid-cols-2">
                    <div>
                      <dt className="text-xs text-[var(--color-text-secondary)]">Expected</dt>
                      <dd className="mt-1 break-words font-mono text-sm">
                        {finding.expected ?? "—"}
                      </dd>
                    </div>
                    <div>
                      <dt className="text-xs text-[var(--color-text-secondary)]">Actual</dt>
                      <dd className="mt-1 break-words font-mono text-sm">
                        {finding.actual ?? "—"}
                      </dd>
                    </div>
                  </dl>
                )}
                {finding.field_references?.length ? (
                  <p className="mt-3 text-sm text-[var(--color-text-secondary)]">
                    Related fields: {finding.field_references.join(", ")}
                  </p>
                ) : null}
              </article>
            ))}
          </section>
        )}
        <nav className="flex flex-wrap gap-3" aria-label="TruthOCR pages">
          <Link
            className="rounded border border-[var(--color-border)] px-4 py-2 text-sm"
            to={`/t/${orgSlug}/documents/${documentId}/ocr/text`}
          >
            OCR text
          </Link>
          <Link
            className="rounded border border-[var(--color-border)] px-4 py-2 text-sm"
            to={`/t/${orgSlug}/documents/${documentId}/ocr/classification`}
          >
            Classification
          </Link>
          <Link
            className="rounded border border-[var(--color-border)] px-4 py-2 text-sm"
            to={`/t/${orgSlug}/documents/${documentId}/ocr/extraction`}
          >
            Extraction
          </Link>
        </nav>
      </div>
    </PageFrame>
  );
}
