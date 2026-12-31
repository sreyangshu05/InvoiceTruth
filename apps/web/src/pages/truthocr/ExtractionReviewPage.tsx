import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

interface FieldExtraction {
  id: string;
  field_name: string;
  raw_value: string | null;
  normalized_value: string | null;
  source_page: number | null;
  source_bbox: Record<string, unknown> | null;
  source_snippet: string | null;
  extraction_method: string;
  provider: string;
  confidence: number | null;
  validation_status: "pending" | "valid" | "warning" | "invalid" | "requires_review";
  revision: number;
  corrected_value: string | null;
  corrected_by_user_id: string | null;
  corrected_at: string | null;
  correction_note: string | null;
}

interface StructuredExtraction {
  id: string;
  schema_name: string;
  schema_version: string;
  extraction_data: Record<string, unknown>;
  extraction_method: string;
  provider: string;
  status: "pending_validation" | "valid" | "invalid" | "review_required";
  validation_summary: Record<string, number> | null;
}

interface LineItem {
  description: string;
  quantity: string | null;
  unit: string | null;
  unit_price: string | null;
  discount: string | null;
  tax_rate: string | null;
  tax_amount: string | null;
  line_total: string | null;
}

interface ValidationFinding {
  rule_code: string;
  severity: "info" | "warning" | "error" | "critical";
  message: string;
  expected: string | null;
  actual: string | null;
  field_references: string[] | null;
}

interface ExtractionDetailResponse {
  extraction: StructuredExtraction;
  fields: FieldExtraction[];
  line_items: LineItem[];
  validation_findings: ValidationFinding[];
}

const STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  pending_validation: "Pending Validation",
  valid: "Valid",
  invalid: "Invalid",
  review_required: "Review Required",
};

const STATUS_COLORS: Record<string, string> = {
  pending: "bg-[var(--color-border)] text-[var(--color-text-secondary)]",
  pending_validation: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
  valid: "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]",
  invalid: "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]",
  review_required: "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]",
};

const VALIDATION_STATUS_LABELS: Record<string, string> = {
  pending: "Pending",
  valid: "Valid",
  warning: "Warning",
  invalid: "Invalid",
  requires_review: "Requires Review",
};

const VALIDATION_STATUS_COLORS: Record<string, string> = {
  pending: "bg-[var(--color-border)] text-[var(--color-text-secondary)]",
  valid: "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]",
  warning: "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]",
  invalid: "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]",
  requires_review: "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]",
};

const SEVERITY_LABELS: Record<string, string> = {
  info: "Info",
  warning: "Warning",
  error: "Error",
  critical: "Critical",
};

const SEVERITY_COLORS: Record<string, string> = {
  info: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
  warning: "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]",
  error: "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]",
  critical: "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]",
};

export function ExtractionReviewPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [data, setData] = useState<ExtractionDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [extractionRes, fieldsRes, findingsRes] = await Promise.all([
        fetch(`/api/v1/documents/${documentId}/ocr/extraction`, { credentials: "include" }),
        fetch(`/api/v1/documents/${documentId}/ocr/extraction/fields`, { credentials: "include" }),
        fetch(`/api/v1/documents/${documentId}/ocr/validation`, { credentials: "include" }),
      ]);

      if (!extractionRes.ok) throw new Error("Extraction not available");
      if (!fieldsRes.ok) throw new Error("Fields not available");
      if (!findingsRes.ok && findingsRes.status !== 404)
        throw new Error("Validation findings not available");

      const [extraction, fields, findings] = await Promise.all([
        extractionRes.json(),
        fieldsRes.json(),
        findingsRes.ok ? findingsRes.json() : Promise.resolve({ items: [] }),
      ]);

      setData({
        extraction,
        fields: fields as FieldExtraction[],
        line_items: (extraction.extraction_data.line_items as LineItem[]) || [],
        validation_findings: findings.items as ValidationFinding[],
      });
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to load extraction");
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCorrectField = useCallback(
    async (fieldId: string, correctedValue: string, note?: string) => {
      setSaving(fieldId);
      try {
        const response = await fetch(
          `/api/v1/documents/${documentId}/ocr/extraction/fields/${fieldId}/correct`,
          {
            method: "PATCH",
            credentials: "include",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": readCsrfToken() || "",
            },
            body: JSON.stringify({ corrected_value: correctedValue, note }),
          },
        );
        if (!response.ok) {
          const err = await response.json().catch(() => ({ detail: "Correction failed" }));
          throw new Error(err.detail || "Correction failed");
        }
        await loadData();
      } catch (cause) {
        alert(cause instanceof Error ? cause.message : "Correction failed");
      } finally {
        setSaving(null);
      }
    },
    [documentId, loadData],
  );

  const handleConfirmField = useCallback(
    async (fieldId: string, note?: string) => {
      setSaving(fieldId);
      try {
        const response = await fetch(
          `/api/v1/documents/${documentId}/ocr/extraction/fields/${fieldId}/confirm`,
          {
            method: "POST",
            credentials: "include",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": readCsrfToken() || "",
            },
            body: JSON.stringify({ note }),
          },
        );
        if (!response.ok) {
          const err = await response.json().catch(() => ({ detail: "Confirmation failed" }));
          throw new Error(err.detail || "Confirmation failed");
        }
        await loadData();
      } catch (cause) {
        alert(cause instanceof Error ? cause.message : "Confirmation failed");
      } finally {
        setSaving(null);
      }
    },
    [documentId, loadData],
  );

  if (loading) return <LoadingState label="Loading extraction" />;
  if (error || !data)
    return (
      <ErrorState
        title="Extraction unavailable"
        description={error ?? undefined}
        onRetry={() => loadData()}
      />
    );

  const { extraction, fields, validation_findings } = data;
  const canCorrect = capabilities.has("extraction.correct");

  const fieldsByStatus = fields.reduce(
    (acc, field) => {
      if (!acc[field.validation_status]) acc[field.validation_status] = [];
      acc[field.validation_status].push(field);
      return acc;
    },
    {} as Record<string, FieldExtraction[]>,
  );

  const validationCounts = extraction.validation_summary || {};

  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "OCR Processing", to: `/t/${orgSlug}/documents/${documentId}/ocr` },
        { label: "Extraction Review" },
      ]}
      title="Extraction Review"
      description="Review and correct extracted financial fields, line items, and validation findings"
    >
      <div className="space-y-6">
        {!capabilitiesLoading && !canCorrect && (
          <p className="rounded bg-[var(--color-surface-subtle)] p-3 text-sm text-[var(--color-text-secondary)]">
            You can view extracted data, but your organization role cannot correct or confirm
            fields.
          </p>
        )}
        {/* Header with Status */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold">
                Extraction: {extraction.schema_name} v{extraction.schema_version}
              </h2>
              <p className="text-sm text-[var(--color-text-secondary)]">
                Method: {extraction.extraction_method} • Provider: {extraction.provider} •
                <span
                  className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${STATUS_COLORS[extraction.status]}`}
                >
                  {STATUS_LABELS[extraction.status]}
                </span>
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to={`/t/${orgSlug}/documents/${documentId}/ocr/text`}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                View OCR Text
              </Link>
              <Link
                to={`/t/${orgSlug}/documents/${documentId}/ocr/classification`}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                View Classification
              </Link>
              <Link
                to={`/t/${orgSlug}/documents/${documentId}/ocr/validation`}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                View Validation
              </Link>
            </div>
          </div>
        </section>

        {/* Validation Summary */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h3 className="font-semibold">Validation Summary</h3>
          <div className="mt-4 flex flex-wrap gap-4">
            <div
              className={`inline-flex items-center px-3 py-2 rounded text-sm font-medium ${SEVERITY_COLORS.error}`}
            >
              Errors: {validationCounts.error ?? 0}
            </div>
            <div
              className={`inline-flex items-center px-3 py-2 rounded text-sm font-medium ${SEVERITY_COLORS.warning}`}
            >
              Warnings: {validationCounts.warning ?? 0}
            </div>
            <div
              className={`inline-flex items-center px-3 py-2 rounded text-sm font-medium ${SEVERITY_COLORS.info}`}
            >
              Info: {validationCounts.info ?? 0}
            </div>
            <div
              className={`inline-flex items-center px-3 py-2 rounded text-sm font-medium ${SEVERITY_COLORS.critical}`}
            >
              Critical: {validationCounts.critical ?? 0}
            </div>
          </div>
        </section>

        {/* Fields Grid */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-4">
            <h3 className="font-semibold">Extracted Fields ({fields.length})</h3>
            <div className="flex flex-wrap gap-2">
              {Object.entries(fieldsByStatus).map(([status, fields]) => (
                <span
                  key={status}
                  className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${VALIDATION_STATUS_COLORS[status]}`}
                >
                  {VALIDATION_STATUS_LABELS[status]}: {fields.length}
                </span>
              ))}
            </div>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-[var(--color-text-secondary)] border-b border-[var(--color-border)]">
                  <th className="p-3">Field</th>
                  <th className="p-3">Raw Value</th>
                  <th className="p-3">Normalized Value</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Confidence</th>
                  <th className="p-3">Source</th>
                  <th className="p-3">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--color-border)]">
                {fields.map((field) => (
                  <tr key={field.id} className="hover:bg-[var(--color-surface-subtle)]">
                    <td className="p-3 font-mono text-sm">{field.field_name}</td>
                    <td className="p-3 max-w-xs truncate">{field.raw_value ?? "—"}</td>
                    <td className="p-3 max-w-xs truncate">{field.normalized_value ?? "—"}</td>
                    <td className="p-3">
                      <span
                        className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${VALIDATION_STATUS_COLORS[field.validation_status]}`}
                      >
                        {VALIDATION_STATUS_LABELS[field.validation_status]}
                      </span>
                      {field.revision > 1 && (
                        <span className="ml-2 text-xs text-[var(--color-text-secondary)]">
                          rev {field.revision}
                        </span>
                      )}
                    </td>
                    <td className="p-3">
                      {field.confidence !== null ? (
                        <span
                          className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${
                            field.confidence! >= 0.9
                              ? "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]"
                              : field.confidence! >= 0.7
                                ? "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]"
                                : "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]"
                          }`}
                        >
                          {(field.confidence! * 100).toFixed(0)}%
                        </span>
                      ) : (
                        <span className="text-[var(--color-text-secondary)]">—</span>
                      )}
                    </td>
                    <td className="p-3 text-[var(--color-text-secondary)] text-xs">
                      {field.source_page ? `Page ${field.source_page}` : "—"}
                      {field.source_snippet && (
                        <span className="ml-2 truncate max-w-[200px]">
                          «{field.source_snippet}»
                        </span>
                      )}
                    </td>
                    <td className="p-3">
                      <div className="flex gap-2">
                        {canCorrect && field.validation_status !== "valid" && (
                          <button
                            type="button"
                            onClick={() => {
                              const corrected = prompt(
                                "Enter corrected value:",
                                field.corrected_value ||
                                  field.normalized_value ||
                                  field.raw_value ||
                                  "",
                              );
                              if (corrected !== null) handleCorrectField(field.id, corrected);
                            }}
                            disabled={saving === field.id}
                            className="rounded border border-[var(--color-border)] px-3 py-1 text-xs"
                          >
                            {saving === field.id ? "Saving…" : "Correct"}
                          </button>
                        )}
                        {canCorrect && field.validation_status !== "valid" && (
                          <button
                            type="button"
                            onClick={() => {
                              if (confirm("Confirm this field as correct?"))
                                handleConfirmField(field.id);
                            }}
                            disabled={saving === field.id}
                            className="rounded bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)] border border-[var(--color-verified-text)]/30 px-3 py-1 text-xs"
                          >
                            Confirm
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Line Items */}
        {data.line_items.length > 0 && (
          <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <h3 className="font-semibold mb-4">Line Items ({data.line_items.length})</h3>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-[var(--color-text-secondary)] border-b border-[var(--color-border)]">
                    <th className="p-3">Description</th>
                    <th className="p-3">Qty</th>
                    <th className="p-3">Unit</th>
                    <th className="p-3">Unit Price</th>
                    <th className="p-3">Discount</th>
                    <th className="p-3">Tax Rate</th>
                    <th className="p-3">Tax Amt</th>
                    <th className="p-3">Line Total</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--color-border)]">
                  {data.line_items.map((item, i) => (
                    <tr key={i} className="hover:bg-[var(--color-surface-subtle)]">
                      <td className="p-3">{item.description}</td>
                      <td className="p-3 text-right">{item.quantity ?? "—"}</td>
                      <td className="p-3">{item.unit ?? "—"}</td>
                      <td className="p-3 text-right">{item.unit_price ?? "—"}</td>
                      <td className="p-3 text-right">{item.discount ?? "—"}</td>
                      <td className="p-3 text-right">{item.tax_rate ?? "—"}</td>
                      <td className="p-3 text-right">{item.tax_amount ?? "—"}</td>
                      <td className="p-3 text-right font-medium">{item.line_total ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {fields.length === 0 && (
          <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-6 text-center">
            <h3 className="font-semibold">No extracted fields</h3>
            <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
              TruthOCR did not return structured fields for this document.
            </p>
          </section>
        )}

        {/* Validation Findings */}
        {validation_findings.length > 0 && (
          <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <h3 className="font-semibold mb-4">
              Validation Findings ({validation_findings.length})
            </h3>
            <div className="space-y-3">
              {validation_findings.map((finding, i) => (
                <div
                  key={i}
                  className={`rounded border p-4 ${finding.severity === "error" || finding.severity === "critical" ? "border-[var(--color-blocking-text)]/30 bg-[var(--color-blocking-surface)]/5" : finding.severity === "warning" ? "border-[var(--color-warning-text)]/30 bg-[var(--color-warning-surface)]/5" : "border-[var(--color-border)]"}`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="flex flex-wrap items-center gap-2">
                      <span
                        className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${SEVERITY_COLORS[finding.severity]}`}
                      >
                        {SEVERITY_LABELS[finding.severity]}
                      </span>
                      <code className="text-sm font-mono">{finding.rule_code}</code>
                    </div>
                  </div>
                  <p className="mt-2 text-sm">{finding.message}</p>
                  {(finding.expected || finding.actual) && (
                    <dl className="mt-2 grid grid-cols-2 gap-2 text-sm text-[var(--color-text-secondary)]">
                      {finding.expected && (
                        <>
                          <dt>Expected</dt>
                          <dd className="font-mono">{finding.expected}</dd>
                        </>
                      )}
                      {finding.actual && (
                        <>
                          <dt>Actual</dt>
                          <dd className="font-mono">{finding.actual}</dd>
                        </>
                      )}
                    </dl>
                  )}
                  {finding.field_references && finding.field_references.length > 0 && (
                    <p className="mt-2 text-xs text-[var(--color-text-secondary)]">
                      Fields: {finding.field_references.join(", ")}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Navigation */}
        <nav className="flex gap-3" aria-label="OCR Results Navigation">
          <Link
            to={`/t/${orgSlug}/documents/${documentId}/ocr/text`}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
          >
            View OCR Text
          </Link>
          <Link
            to={`/t/${orgSlug}/documents/${documentId}/ocr/classification`}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
          >
            View Classification
          </Link>
          <Link
            to={`/t/${orgSlug}/documents/${documentId}/ocr/validation`}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
          >
            View Validation
          </Link>
        </nav>
      </div>
    </PageFrame>
  );
}
