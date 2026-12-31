import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

interface DocumentClassification {
  id: string;
  predicted_type: string;
  predicted_confidence: number | null;
  predicted_signals: Record<string, unknown> | null;
  corrected_type: string | null;
  corrected_by_user_id: string | null;
  corrected_at: string | null;
  correction_note: string | null;
  review_status: "unreviewed" | "in_review" | "reviewed" | "review_required";
  provider: string;
  provider_metadata: Record<string, unknown> | null;
}

const DOCUMENT_TYPES = [
  "sales_invoice",
  "purchase_invoice",
  "credit_note",
  "debit_note",
  "purchase_order",
  "sales_order",
  "delivery_challan",
  "goods_receipt_note",
  "proof_of_delivery",
  "receipt",
  "bank_statement",
  "payment_confirmation",
  "expense_document",
  "contract",
  "service_agreement",
  "other_business_document",
  "unknown",
];

const TYPE_LABELS: Record<string, string> = {
  sales_invoice: "Sales Invoice",
  purchase_invoice: "Purchase Invoice",
  credit_note: "Credit Note",
  debit_note: "Debit Note",
  purchase_order: "Purchase Order",
  sales_order: "Sales Order",
  delivery_challan: "Delivery Challan",
  goods_receipt_note: "Goods Receipt Note",
  proof_of_delivery: "Proof of Delivery",
  receipt: "Receipt",
  bank_statement: "Bank Statement",
  payment_confirmation: "Payment Confirmation",
  expense_document: "Expense Document",
  contract: "Contract",
  service_agreement: "Service Agreement",
  other_business_document: "Other Business Document",
  unknown: "Unknown / Unclassified",
};

export function ClassificationReviewPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [classification, setClassification] = useState<DocumentClassification | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [correctionNote, setCorrectionNote] = useState("");
  const [selectedCorrectionType, setSelectedCorrectionType] = useState("");

  const loadClassification = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/classification`, {
        credentials: "include",
      });
      if (!response.ok) {
        if (response.status === 404)
          throw new Error("Classification not available (job may not be completed)");
        throw new Error("Failed to load classification");
      }
      const data = (await response.json()) as DocumentClassification;
      setClassification(data);
      if (data.corrected_type) {
        setSelectedCorrectionType(data.corrected_type);
      } else {
        setSelectedCorrectionType(data.predicted_type);
      }
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to load classification");
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    loadClassification();
  }, [loadClassification]);

  const handleCorrect = useCallback(async () => {
    if (!selectedCorrectionType || !classification) return;
    setSaving(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/classification/correct`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": readCsrfToken() || "",
        },
        body: JSON.stringify({
          classification_id: classification?.id,
          corrected_type: selectedCorrectionType,
          note: correctionNote,
        }),
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: "Correction failed" }));
        throw new Error(err.detail || "Correction failed");
      }
      await loadClassification();
      setCorrectionNote("");
    } catch (cause) {
      alert(cause instanceof Error ? cause.message : "Correction failed");
    } finally {
      setSaving(false);
    }
  }, [documentId, classification, selectedCorrectionType, correctionNote, loadClassification]);

  const handleConfirm = useCallback(async () => {
    if (!classification) return;
    setSaving(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/classification/confirm`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": readCsrfToken() || "",
        },
        body: JSON.stringify({
          classification_id: classification.id,
          note: correctionNote,
        }),
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: "Confirmation failed" }));
        throw new Error(err.detail || "Confirmation failed");
      }
      await loadClassification();
      setCorrectionNote("");
    } catch (cause) {
      alert(cause instanceof Error ? cause.message : "Confirmation failed");
    } finally {
      setSaving(false);
    }
  }, [documentId, classification, correctionNote, loadClassification]);

  const handleReject = useCallback(async () => {
    if (!classification) return;
    setSaving(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/classification/reject`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": readCsrfToken() || "",
        },
        body: JSON.stringify({
          classification_id: classification.id,
          note: correctionNote,
        }),
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: "Rejection failed" }));
        throw new Error(err.detail || "Rejection failed");
      }
      await loadClassification();
      setCorrectionNote("");
    } catch (cause) {
      alert(cause instanceof Error ? cause.message : "Rejection failed");
    } finally {
      setSaving(false);
    }
  }, [documentId, classification, correctionNote, loadClassification]);

  const canReview = capabilities.has("extraction.correct");

  if (loading) return <LoadingState label="Loading classification" />;
  if (error || !classification)
    return (
      <ErrorState
        title="Classification unavailable"
        description={error ?? undefined}
        onRetry={() => loadClassification()}
      />
    );

  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "OCR Processing", to: `/t/${orgSlug}/documents/${documentId}/ocr` },
        { label: "Classification Review" },
      ]}
      title="Classification Review"
      description="Review and correct the document type classification"
    >
      <div className="space-y-6">
        {/* Header */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold">Document Classification</h2>
              <p className="text-sm text-[var(--color-text-secondary)] mt-1">
                Provider: {classification.provider} •
                <span
                  className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${getStatusColor(classification.review_status)}`}
                >
                  {getReviewStatusLabel(classification.review_status)}
                </span>
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to={`/t/${orgSlug}/documents/${documentId}/ocr/text`}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                View OCR Text
              </Link>
              <Link
                to={`/t/${orgSlug}/documents/${documentId}/ocr/extraction`}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                View Extraction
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

        {/* Predicted Classification */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h3 className="font-semibold mb-4">System Prediction</h3>
          <div className="grid gap-4 md:grid-cols-3">
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Predicted Type</dt>
              <dd className="font-mono text-lg font-semibold">
                {TYPE_LABELS[classification.predicted_type] ?? classification.predicted_type}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Confidence</dt>
              <dd className="font-mono text-lg font-semibold">
                {classification.predicted_confidence !== null
                  ? `${(classification.predicted_confidence * 100).toFixed(1)}%`
                  : "—"}
              </dd>
            </div>
            <div>
              <dt className="text-sm text-[var(--color-text-secondary)]">Provider</dt>
              <dd className="font-mono">{classification.provider}</dd>
            </div>
          </div>

          {classification.predicted_signals &&
            Object.keys(classification.predicted_signals).length > 0 && (
              <div className="mt-4">
                <dt className="text-sm text-[var(--color-text-secondary)]">Supporting Signals</dt>
                <dd className="mt-2">
                  <pre className="rounded bg-[var(--color-surface-subtle)] p-3 text-sm overflow-x-auto">
                    {JSON.stringify(classification.predicted_signals, null, 2)}
                  </pre>
                </dd>
              </div>
            )}
        </section>

        {/* Human Correction */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h3 className="font-semibold mb-4">Human Review</h3>

          {classification.corrected_type && (
            <div className="mb-4 p-4 rounded bg-[var(--color-verified-surface)]/5 border border-[var(--color-verified-text)]/30">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium text-[var(--color-verified-text)]">
                    Classification Corrected
                  </p>
                  <p className="text-sm text-[var(--color-text-secondary)]">
                    Changed from <code className="font-mono">{classification.predicted_type}</code>{" "}
                    to <code className="font-mono">{classification.corrected_type}</code>
                  </p>
                  {classification.correction_note && (
                    <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
                      Note: {classification.correction_note}
                    </p>
                  )}
                  <p className="mt-2 text-xs text-[var(--color-text-secondary)]">
                    Corrected by {classification.corrected_by_user_id?.slice(0, 8)}… at{" "}
                    {new Date(classification.corrected_at!).toLocaleString()}
                  </p>
                </div>
              </div>
            </div>
          )}

          {!capabilitiesLoading && !canReview && (
            <p className="mb-4 rounded bg-[var(--color-surface-subtle)] p-3 text-sm text-[var(--color-text-secondary)]">
              You can view the classification, but your organization role cannot review or change
              it.
            </p>
          )}
          <div className="grid gap-4 md:grid-cols-2">
            <div>
              <label className="block text-sm mb-1">Corrected Document Type</label>
              <select
                value={selectedCorrectionType || classification.predicted_type}
                onChange={(e) => setSelectedCorrectionType(e.target.value)}
                disabled={!canReview || capabilitiesLoading || saving}
                className="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 disabled:opacity-60"
              >
                {DOCUMENT_TYPES.map((type) => (
                  <option key={type} value={type}>
                    {TYPE_LABELS[type]}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-sm mb-1">Review Note (optional)</label>
              <textarea
                value={correctionNote}
                onChange={(e) => setCorrectionNote(e.target.value)}
                placeholder="Reason for correction…"
                rows={3}
                disabled={!canReview || capabilitiesLoading || saving}
                className="w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 disabled:opacity-60"
              />
            </div>
          </div>

          <div className="mt-4 flex flex-wrap gap-3">
            {canReview && !capabilitiesLoading && !classification.corrected_type && (
              <button
                type="button"
                disabled={saving || selectedCorrectionType === classification.predicted_type}
                onClick={handleCorrect}
                className="rounded bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
              >
                {saving ? "Correcting…" : "Correct Classification"}
              </button>
            )}
            {canReview && !capabilitiesLoading && !classification.corrected_type && (
              <button
                type="button"
                disabled={saving}
                onClick={handleConfirm}
                className="rounded border border-[var(--color-verified-text)] bg-[var(--color-verified-surface)]/5 text-[var(--color-verified-text)] px-4 py-2 text-sm disabled:opacity-50"
              >
                {saving ? "Confirming…" : "Confirm Prediction"}
              </button>
            )}
            {canReview && !capabilitiesLoading && !classification.corrected_type && (
              <button
                type="button"
                disabled={saving}
                onClick={handleReject}
                className="rounded border border-[var(--color-warning-text)] bg-[var(--color-warning-surface)]/5 text-[var(--color-warning-text)] px-4 py-2 text-sm disabled:opacity-50"
              >
                {saving ? "Rejecting…" : "Reject / Flag for Re-review"}
              </button>
            )}
          </div>

          {correctionNote && (
            <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
              Note: {correctionNote}
            </p>
          )}
        </section>

        {/* Metadata */}
        <section className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h3 className="font-semibold mb-4">Metadata</h3>
          <dl className="grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
            <dt className="text-[var(--color-text-secondary)]">Provider</dt>
            <dd className="font-mono">{classification.provider}</dd>
            <dt className="text-[var(--color-text-secondary)]">Review Status</dt>
            <dd>
              <span
                className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${getStatusColor(classification.review_status)}`}
              >
                {getReviewStatusLabel(classification.review_status)}
              </span>
            </dd>
            <dt className="text-[var(--color-text-secondary)]">Predicted Type</dt>
            <dd className="font-mono">{classification.predicted_type}</dd>
            <dt className="text-[var(--color-text-secondary)]">Corrected Type</dt>
            <dd className="font-mono">{classification.corrected_type ?? "—"}</dd>
            <dt className="text-[var(--color-text-secondary)]">Confidence</dt>
            <dd>
              {classification.predicted_confidence !== null
                ? `${(classification.predicted_confidence * 100).toFixed(1)}%`
                : "—"}
            </dd>
            <dt className="text-[var(--color-text-secondary)]">Corrected By</dt>
            <dd className="font-mono">{classification.corrected_by_user_id?.slice(0, 8) ?? "—"}</dd>
            <dt className="text-[var(--color-text-secondary)]">Corrected At</dt>
            <dd>
              {classification.corrected_at
                ? new Date(classification.corrected_at).toLocaleString()
                : "—"}
            </dd>
          </dl>
        </section>

        {/* Navigation */}
        <nav className="flex gap-3" aria-label="OCR Results Navigation">
          <Link
            to={`/t/${orgSlug}/documents/${documentId}/ocr/text`}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
          >
            View OCR Text
          </Link>
          <Link
            to={`/t/${orgSlug}/documents/${documentId}/ocr/extraction`}
            className="rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)]"
          >
            View Extraction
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

function getReviewStatusLabel(status: string): string {
  const labels: Record<string, string> = {
    unreviewed: "Unreviewed",
    in_review: "In Review",
    reviewed: "Reviewed",
    review_required: "Review Required",
  };
  return labels[status] ?? status;
}

function getStatusColor(status: string): string {
  const colors: Record<string, string> = {
    unreviewed: "bg-[var(--color-border)] text-[var(--color-text-secondary)]",
    in_review: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
    reviewed: "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]",
    review_required: "bg-[var(--color-warning-surface)]/10 text-[var(--color-warning-text)]",
  };
  return colors[status] ?? "bg-[var(--color-border)] text-[var(--color-text-secondary)]";
}
