import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";
import { useOrganization } from "@/contexts/useOrganization";

type OCRJobStatus =
  | "queued"
  | "preparing"
  | "ocr_running"
  | "text_ready"
  | "classifying"
  | "extracting"
  | "validating"
  | "review_required"
  | "completed"
  | "failed"
  | "cancelled";

type OCRJobStage =
  | "preparing"
  | "ocr"
  | "classification"
  | "extraction"
  | "validation"
  | "review"
  | null;

interface OCRJobStatusResponse {
  id: string;
  document_id: string;
  status: OCRJobStatus;
  current_stage: OCRJobStage;
  schema_version: string;
  correlation_id: string;
  error_class: string | null;
  error_detail: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

interface OCRAttemptResponse {
  id: string;
  ocr_job_id: string;
  attempt_number: number;
  stage: string;
  provider: string;
  status: "pending" | "running" | "completed" | "failed" | "cancelled";
  started_at: string | null;
  completed_at: string | null;
  error_class: string | null;
  error_detail: string | null;
  provider_metadata: Record<string, unknown> | null;
  created_at: string;
}

interface OCRJobDetailResponse {
  job: OCRJobStatusResponse;
  attempts: OCRAttemptResponse[];
  extracted_text: unknown;
  classification: unknown;
  extraction: unknown;
  validation_findings: unknown;
}

const STATUS_LABELS: Record<OCRJobStatus, string> = {
  queued: "Queued",
  preparing: "Preparing",
  ocr_running: "OCR Running",
  text_ready: "Text Ready",
  classifying: "Classifying",
  extracting: "Extracting",
  validating: "Validating",
  review_required: "Review Required",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

const STAGE_LABELS: Record<Exclude<OCRJobStage, null>, string> = {
  preparing: "Preparing",
  ocr: "OCR",
  classification: "Classification",
  extraction: "Extraction",
  validation: "Validation",
  review: "Review",
};

const PROCESS_STEPS = ["OCR", "Classification", "Extraction", "Validation", "Review"];

function getCompletedStep(status: OCRJobStatus, stage: OCRJobStage): number {
  if (status === "completed") return 4;
  if (status === "review_required") return 3;
  if (status === "queued" || status === "preparing" || status === "ocr_running") return -1;
  if (status === "text_ready") return 0;
  if (status === "classifying") return 0;
  if (status === "extracting") return 1;
  if (status === "validating") return 2;
  if (stage === "classification") return 0;
  if (stage === "extraction") return 1;
  if (stage === "validation") return 2;
  if (stage === "review") return 3;
  return -1;
}

function getStatusColor(status: OCRJobStatus): string {
  switch (status) {
    case "completed":
      return "text-[var(--color-verified-text)]";
    case "failed":
    case "cancelled":
      return "text-[var(--color-blocking-text)]";
    case "review_required":
      return "text-[var(--color-warning-text)]";
    default:
      return "text-[var(--color-action)]";
  }
}

function formatDateTime(dateStr: string | null): string {
  if (!dateStr) return "â€”";
  return new Date(dateStr).toLocaleString();
}

function formatDuration(start: string | null, end: string | null): string {
  if (!start || !end) return "â€”";
  const ms = new Date(end).getTime() - new Date(start).getTime();
  const seconds = Math.round(ms / 1000);
  if (seconds < 60) return `${seconds}s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return `${minutes}m`;
  const hours = Math.round(minutes / 60);
  return `${hours}h ${minutes % 60}m`;
}

export function OCRProcessingPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const { activeOrganization } = useOrganization();
  const { capabilities, loading: capabilitiesLoading } = useOrganizationCapabilities();
  const [job, setJob] = useState<OCRJobDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reprocessing, setReprocessing] = useState(false);
  const pollingRef = useRef<number | null>(null);

  const loadJob = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const statusResponse = await fetch(`/api/v1/documents/${documentId}/ocr/status`, {
        credentials: "include",
      });
      if (!statusResponse.ok) {
        if (statusResponse.status === 404) throw new Error("No OCR job found for this document");
        throw new Error("Failed to load OCR job");
      }
      const status = (await statusResponse.json()) as OCRJobStatusResponse;
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/job/${status.id}`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Failed to load OCR job details");
      const data = (await response.json()) as OCRJobDetailResponse;
      setJob(data);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to load OCR job");
    } finally {
      setLoading(false);
    }
  }, [documentId]);

  useEffect(() => {
    loadJob();
  }, [loadJob]);

  useEffect(() => {
    if (!job || ["completed", "failed", "cancelled", "review_required"].includes(job.job.status))
      return;
    pollingRef.current = window.setTimeout(() => {
      void fetch(`/api/v1/documents/${documentId}/ocr/status`, { credentials: "include" })
        .then(async (response) => {
          if (response.ok) {
            const status = (await response.json()) as OCRJobStatusResponse;
            setJob((previous) => (previous ? { ...previous, job: status } : null));
          }
        })
        .catch(() => undefined)
        .finally(() => {
          pollingRef.current = null;
        });
    }, 2000);
    return () => {
      if (pollingRef.current !== null) window.clearTimeout(pollingRef.current);
      pollingRef.current = null;
    };
  }, [documentId, job]);

  const handleReprocess = useCallback(async () => {
    const idempotencyKey = crypto.randomUUID();
    setReprocessing(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/reprocess`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": readCsrfToken() || "",
          "Idempotency-Key": idempotencyKey,
        },
        body: JSON.stringify({ idempotency_key: idempotencyKey }),
      });
      if (!response.ok) {
        const err = await response.json().catch(() => ({ detail: "Reprocess failed" }));
        throw new Error(err.detail || "Reprocess failed");
      }
      await loadJob();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Reprocess failed");
    } finally {
      setReprocessing(false);
    }
  }, [documentId, loadJob]);

  const handleCancel = useCallback(async () => {
    if (!window.confirm("Cancel this OCR job? It cannot be resumed.")) return;
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/cancel`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": readCsrfToken() || "" },
      });
      if (!response.ok) throw new Error("Cancel failed");
      await loadJob();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Cancel failed");
    }
  }, [documentId, loadJob]);

  if (loading) return <LoadingState label="Loading OCR job" />;
  if (error || !job)
    return (
      <ErrorState
        title="OCR job unavailable"
        description={error ?? undefined}
        onRetry={() => loadJob()}
      />
    );

  const { job: jobStatus, attempts } = job;
  const isTerminal = ["completed", "failed", "cancelled"].includes(jobStatus.status);
  const canReprocess = jobStatus.status === "failed" || jobStatus.status === "completed";
  const canCancel = !isTerminal;
  const canRunOCR = capabilities.has("document.ocr");

  return (
    <PageFrame
      breadcrumb={[
        { label: activeOrganization?.name ?? orgSlug, to: `/t/${orgSlug}` },
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "OCR Processing" },
      ]}
      title="OCR Processing"
      description="Monitor and manage TruthOCR document intelligence processing"
    >
      {/* Status Header */}
      <section
        className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-labelledby="status-heading"
      >
        <h2 id="status-heading" className="text-lg font-semibold">
          Processing Status
        </h2>
        <div className="mt-4 grid gap-4 md:grid-cols-4">
          <div>
            <dt className="text-sm text-[var(--color-text-secondary)]">Document</dt>
            <dd className="font-mono text-sm">{documentId.slice(0, 8)}â€¦</dd>
          </div>
          <div>
            <dt className="text-sm text-[var(--color-text-secondary)]">Job ID</dt>
            <dd className="font-mono text-sm">{jobStatus.id.slice(0, 8)}â€¦</dd>
          </div>
          <div>
            <dt className="text-sm text-[var(--color-text-secondary)]">Status</dt>
            <dd className={`font-medium ${getStatusColor(jobStatus.status)} capitalize`}>
              {STATUS_LABELS[jobStatus.status]}
            </dd>
          </div>
          <div>
            <dt className="text-sm text-[var(--color-text-secondary)]">Stage</dt>
            <dd className="font-mono text-sm">
              {jobStatus.current_stage ? STAGE_LABELS[jobStatus.current_stage] : "—"}
            </dd>
          </div>
        </div>

        <div className="mt-6">
          <p className="text-sm text-[var(--color-text-secondary)]">
            {jobStatus.status === "completed"
              ? "Processing completed successfully"
              : jobStatus.status === "failed"
                ? "Processing failed â€” see error details below"
                : jobStatus.status === "cancelled"
                  ? "Processing was cancelled"
                  : jobStatus.status === "review_required"
                    ? "Processing complete â€” human review required"
                    : `Currently in ${jobStatus.current_stage ? STAGE_LABELS[jobStatus.current_stage].toLowerCase() : "queued"} stage`}
          </p>
        </div>
      </section>

      <section
        className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-label="TruthOCR processing steps"
      >
        <h3 className="font-semibold">Processing path</h3>
        <ol className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          {PROCESS_STEPS.map((step, index) => {
            const completedStep = getCompletedStep(jobStatus.status, jobStatus.current_stage);
            const finished = index <= completedStep;
            const active =
              !["completed", "failed", "cancelled"].includes(jobStatus.status) &&
              index === completedStep + 1;
            return (
              <li
                key={step}
                className={`rounded border p-3 ${active ? "border-[var(--color-action)] bg-[var(--color-surface-subtle)]" : "border-[var(--color-border)]"}`}
              >
                <span
                  className={`text-xs font-semibold uppercase tracking-wide ${finished ? "text-[var(--color-verified-text)]" : active ? "text-[var(--color-action)]" : "text-[var(--color-text-secondary)]"}`}
                >
                  {finished ? "Complete" : active ? "In progress" : "Next"}
                </span>
                <p className="mt-1 font-medium">{step}</p>
              </li>
            );
          })}
        </ol>
        {(jobStatus.status === "failed" || jobStatus.status === "cancelled") && (
          <p className="mt-3 text-sm text-[var(--color-blocking-text)]">
            The processing path stopped at{" "}
            {jobStatus.current_stage ? STAGE_LABELS[jobStatus.current_stage] : "the current stage"}.
          </p>
        )}
      </section>

      {/* Timing Info */}
      <section className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
        <h3 className="font-semibold">Timing</h3>
        <dl className="mt-4 grid grid-cols-2 gap-x-6 gap-y-3 text-sm">
          <dt className="text-[var(--color-text-secondary)]">Created</dt>
          <dd>{formatDateTime(jobStatus.created_at)}</dd>
          <dt className="text-[var(--color-text-secondary)]">Started</dt>
          <dd>{formatDateTime(jobStatus.started_at)}</dd>
          <dt className="text-[var(--color-text-secondary)]">Completed</dt>
          <dd>{formatDateTime(jobStatus.completed_at)}</dd>
          <dt className="text-[var(--color-text-secondary)]">Total Duration</dt>
          <dd>{formatDuration(jobStatus.started_at, jobStatus.completed_at)}</dd>
        </dl>
      </section>

      {/* Attempts */}
      {attempts.length > 0 && (
        <section className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h3 className="font-semibold">Processing Attempts</h3>
          <div className="mt-4 space-y-3">
            {attempts.map((attempt) => (
              <div key={attempt.id} className="rounded border border-[var(--color-border)] p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-sm">#{attempt.attempt_number}</span>
                    <span className="text-sm capitalize">{attempt.stage}</span>
                    <span className="font-mono text-sm text-[var(--color-text-secondary)]">
                      {attempt.provider}
                    </span>
                    <span
                      className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${
                        attempt.status === "completed"
                          ? "bg-[var(--color-verified-surface)]/10 text-[var(--color-verified-text)]"
                          : attempt.status === "failed"
                            ? "bg-[var(--color-blocking-surface)]/10 text-[var(--color-blocking-text)]"
                            : attempt.status === "running"
                              ? "bg-[var(--color-action)]/10 text-[var(--color-action)]"
                              : "bg-[var(--color-border)] text-[var(--color-text-secondary)]"
                      }`}
                    >
                      {attempt.status}
                    </span>
                  </div>
                  <div className="flex items-center gap-3 text-sm text-[var(--color-text-secondary)]">
                    <span>Started: {formatDateTime(attempt.started_at)}</span>
                    <span>Ended: {formatDateTime(attempt.completed_at)}</span>
                    <span>
                      Duration: {formatDuration(attempt.started_at, attempt.completed_at)}
                    </span>
                    {attempt.error_class && (
                      <span className="text-[var(--color-blocking-text)]">
                        Error: {attempt.error_class}
                        {attempt.error_detail && ` â€” ${attempt.error_detail}`}
                      </span>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Error Details */}
      {jobStatus.error_class && (
        <section
          className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-blocking-text)]/30 bg-[var(--color-blocking-surface)]/5 p-5"
          role="alert"
        >
          <h3 className="font-semibold text-[var(--color-blocking-text)]">Error Details</h3>
          <dl className="mt-3 grid gap-2 text-sm">
            <dt className="text-[var(--color-text-secondary)]">Error Class</dt>
            <dd className="font-mono">{jobStatus.error_class}</dd>
            <dt className="text-[var(--color-text-secondary)]">Detail</dt>
            <dd>{jobStatus.error_detail ?? "No additional detail"}</dd>
          </dl>
        </section>
      )}

      {/* Actions */}
      <section className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
        <h3 className="font-semibold">Actions</h3>
        <div className="mt-4 flex flex-wrap gap-3">
          {canReprocess && canRunOCR && (
            <button
              type="button"
              disabled={reprocessing}
              onClick={handleReprocess}
              className="rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
            >
              {reprocessing ? "Reprocessingâ€¦" : "Reprocess Document"}
            </button>
          )}
          {canCancel && canRunOCR && (
            <button
              type="button"
              onClick={handleCancel}
              className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
            >
              Cancel Processing
            </button>
          )}
          {jobStatus.status === "review_required" && (
            <Link
              to={`/t/${orgSlug}/documents/${documentId}/ocr/extraction`}
              className="rounded-[var(--radius-md)] bg-[var(--color-warning-surface)] px-4 py-2 text-sm font-semibold text-[var(--color-warning-text)]"
            >
              Review Extraction
            </Link>
          )}
          {jobStatus.status === "completed" && (
            <Link
              to={`/t/${orgSlug}/documents/${documentId}/ocr/extraction`}
              className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
            >
              View Extraction Results
            </Link>
          )}
          <Link
            to={`/t/${orgSlug}/documents/${documentId}`}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
          >
            Back to Document
          </Link>
        </div>
        {!capabilitiesLoading && !canRunOCR && (canReprocess || canCancel) && (
          <p className="mt-3 text-sm text-[var(--color-text-secondary)]">
            Your role allows viewing this job, but not changing OCR processing.
          </p>
        )}
      </section>

      {/* Navigation */}
      <nav className="mt-6 flex gap-3" aria-label="OCR Results Navigation">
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
    </PageFrame>
  );
}
