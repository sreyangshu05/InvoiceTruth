import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router";

import { readCsrfToken } from "@/auth";
import { EmptyState, ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";
import { useOrganization } from "@/contexts/useOrganization";
import { useOrganizationCapabilities } from "@/contexts/useOrganizationCapabilities";

type DocumentRecord = {
  id: string;
  original_filename: string;
  security_scan_status: "quarantined" | "clean" | "rejected" | "unavailable";
  content_type: string;
  file_size_bytes: number;
  category: string | null;
  lifecycle_status: string;
  processing_status: string | null;
  created_at: string;
};

type QueueItem = {
  id: string;
  idempotencyKey: string;
  file: File;
  progress: number;
  state: "queued" | "uploading" | "received" | "failed";
  message?: string;
};

type ListResponse = { items: DocumentRecord[]; total: number; limit: number; offset: number };
type AuditEntry = {
  event_type: string;
  outcome: string;
  actor_user_id: string | null;
  correlation_id: string;
  reason_code: string | null;
  occurred_at: string;
};
type DocumentVersionRecord = {
  id: string;
  document_id: string;
  version_number: number;
  original_filename: string;
  content_type: string;
  file_size_bytes: number;
  checksum_sha256: string;
  security_scan_status: string;
  created_at: string;
};
type DuplicateReview = {
  id: string;
  candidate_document_id: string;
  candidate_filename: string;
  status: "pending" | "reviewed";
  decision: "duplicate" | "distinct" | null;
};

const ACCEPT = ".pdf,.jpg,.jpeg,.png,.tif,.tiff";
const MAX_FILE_BYTES = 1_000_000;
const ALLOWED_SUFFIXES = new Set(["pdf", "jpg", "jpeg", "png", "tif", "tiff"]);

function uploadFile(
  file: File,
  category: string,
  idempotencyKey: string,
  onProgress: (progress: number) => void,
  registerRequest: (request: XMLHttpRequest | null) => void,
): Promise<DocumentRecord> {
  return new Promise((resolve, reject) => {
    const csrf = readCsrfToken();
    if (!csrf) {
      reject(new Error("Your session could not be verified. Reload and try again."));
      return;
    }
    const body = new FormData();
    body.set("file", file);
    if (category) body.set("category", category);
    const xhr = new XMLHttpRequest();
    registerRequest(xhr);
    xhr.open("POST", "/api/v1/documents/upload");
    xhr.withCredentials = true;
    xhr.setRequestHeader("X-CSRF-Token", csrf);
    xhr.setRequestHeader("Idempotency-Key", idempotencyKey);
    xhr.upload.onprogress = (event) => {
      if (event.lengthComputable) onProgress(Math.round((event.loaded / event.total) * 100));
    };
    xhr.onerror = () => {
      registerRequest(null);
      reject(new Error("Network error. Retry this file when connected."));
    };
    xhr.onabort = () => {
      registerRequest(null);
      reject(new Error("Upload cancelled; retry uses the same safe upload key."));
    };
    xhr.onload = () => {
      registerRequest(null);
      if (xhr.status >= 200 && xhr.status < 300) {
        try {
          resolve(JSON.parse(xhr.responseText) as DocumentRecord);
        } catch {
          reject(
            new Error(
              "The server response could not be read. Retry safely using this upload attempt.",
            ),
          );
        }
        return;
      }
      try {
        const problem = JSON.parse(xhr.responseText) as { detail?: string; title?: string };
        reject(new Error(problem.detail ?? problem.title ?? "Upload failed."));
      } catch {
        reject(new Error("Upload failed."));
      }
    };
    xhr.send(body);
  });
}

export function DocumentHubPage() {
  const { orgSlug = "" } = useParams();
  const { activeOrganization } = useOrganization();
  const {
    capabilities,
    loading: capabilitiesLoading,
    error: capabilitiesError,
  } = useOrganizationCapabilities();
  const [data, setData] = useState<ListResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [search, setSearch] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [sort, setSort] = useState("created_at");
  const [uploadCategory, setUploadCategory] = useState("");
  const [queue, setQueue] = useState<QueueItem[]>([]);
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const uploadLock = useRef(false);
  const [offset, setOffset] = useState(0);
  const [selectedDocumentIds, setSelectedDocumentIds] = useState<string[]>([]);
  const [bulkMessage, setBulkMessage] = useState<string | null>(null);
  const [bulkBusy, setBulkBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const activeUploads = useRef(new Map<string, XMLHttpRequest>());
  const listRequest = useRef<AbortController | null>(null);

  const loadDocuments = useCallback(async () => {
    listRequest.current?.abort();
    const controller = new AbortController();
    listRequest.current = controller;
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: "50", offset: String(offset) });
      if (search.trim()) params.set("search", search.trim());
      if (categoryFilter) params.set("category", categoryFilter);
      if (statusFilter) params.set("status", statusFilter);
      if (dateFrom) params.set("created_after", dateFrom);
      if (dateTo) params.set("created_before", dateTo);
      if (sort !== "created_at") params.set("sort", sort);
      const response = await fetch(`/api/v1/documents?${params}`, {
        credentials: "include",
        signal: controller.signal,
      });
      if (!response.ok)
        throw new Error(
          response.status === 403
            ? "You do not have access to documents."
            : "Documents could not be loaded.",
        );
      const result = (await response.json()) as ListResponse;
      if (!controller.signal.aborted) setData(result);
    } catch (cause) {
      if (!controller.signal.aborted) {
        setError(cause instanceof Error ? cause.message : "Documents could not be loaded.");
      }
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [search, categoryFilter, statusFilter, dateFrom, dateTo, sort, offset]);

  useEffect(() => {
    const timeout = window.setTimeout(() => {
      setOffset(0);
      setSearch(searchInput);
    }, 250);
    return () => window.clearTimeout(timeout);
  }, [searchInput]);

  useEffect(() => {
    void loadDocuments();
    return () => listRequest.current?.abort();
  }, [loadDocuments]);

  function addFiles(fileList: FileList | null) {
    if (!fileList) return;
    const additions = Array.from(fileList).map((file) => {
      const suffix = file.name.split(".").pop()?.toLowerCase() ?? "";
      const reason = !ALLOWED_SUFFIXES.has(suffix)
        ? "Choose a PDF, JPEG, PNG, or TIFF file."
        : file.size > MAX_FILE_BYTES
          ? "This file exceeds the 1 MB development upload limit."
          : undefined;
      return {
        id: crypto.randomUUID(),
        idempotencyKey: crypto.randomUUID(),
        file,
        progress: 0,
        state: reason ? ("failed" as const) : ("queued" as const),
        message: reason,
      };
    });
    setQueue((current) => [...current, ...additions]);
    if (inputRef.current) inputRef.current.value = "";
  }

  async function uploadQueued() {
    if (uploadLock.current) return;
    uploadLock.current = true;
    setUploading(true);
    try {
      for (const item of queue) {
        if (item.state !== "queued" && item.state !== "failed") continue;
        setQueue((current) =>
          current.map((entry) =>
            entry.id === item.id ? { ...entry, state: "uploading", message: undefined } : entry,
          ),
        );
        try {
          await uploadFile(
            item.file,
            uploadCategory,
            item.idempotencyKey,
            (progress) => {
              setQueue((current) =>
                current.map((entry) => (entry.id === item.id ? { ...entry, progress } : entry)),
              );
            },
            (xhr) => {
              if (xhr) activeUploads.current.set(item.id, xhr);
              else activeUploads.current.delete(item.id);
            },
          );
          setQueue((current) =>
            current.map((entry) =>
              entry.id === item.id ? { ...entry, state: "received", progress: 100 } : entry,
            ),
          );
        } catch (cause) {
          const message = cause instanceof Error ? cause.message : "Upload failed.";
          setQueue((current) =>
            current.map((entry) =>
              entry.id === item.id ? { ...entry, state: "failed", message } : entry,
            ),
          );
        }
      }
      await loadDocuments();
    } finally {
      uploadLock.current = false;
      setUploading(false);
    }
  }

  const canUpload = queue.some((item) => item.state === "queued" || item.state === "failed");
  const canUploadDocuments = capabilities.has("document.upload");
  const hasActiveFilters = Boolean(
    searchInput || search || categoryFilter || statusFilter || dateFrom || dateTo,
  );

  function removeQueueItem(itemId: string) {
    if (activeUploads.current.has(itemId)) return;
    setQueue((current) => current.filter((item) => item.id !== itemId));
  }

  function clearFilters() {
    setSelectedDocumentIds([]);
    setSearchInput("");
    setSearch("");
    setCategoryFilter("");
    setStatusFilter("");
    setDateFrom("");
    setDateTo("");
    setSort("created_at");
    setOffset(0);
  }

  async function runBulkAction(action: "archive" | "restore") {
    const csrf = readCsrfToken();
    if (!csrf || selectedDocumentIds.length === 0) {
      setBulkMessage("Select documents and verify your session before continuing.");
      return;
    }
    setBulkBusy(true);
    setBulkMessage(null);
    try {
      const response = await fetch("/api/v1/documents/bulk", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ action, document_ids: selectedDocumentIds }),
      });
      if (!response.ok) throw new Error("The selected documents could not be updated.");
      const result = (await response.json()) as {
        results: { status: string }[];
      };
      const completed = result.results.filter((item) => item.status === "completed").length;
      const failed = result.results.length - completed;
      setBulkMessage(
        `${completed} document${completed === 1 ? "" : "s"} ${action === "archive" ? "archived" : "restored"}${failed ? `; ${failed} could not be changed` : ""}.`,
      );
      setSelectedDocumentIds([]);
      await loadDocuments();
    } catch (cause) {
      setBulkMessage(
        cause instanceof Error ? cause.message : "The selected documents could not be updated.",
      );
    } finally {
      setBulkBusy(false);
    }
  }

  return (
    <PageFrame
      breadcrumb={[
        { label: activeOrganization?.name ?? orgSlug, to: `/t/${orgSlug}` },
        { label: "Documents" },
      ]}
      title="Documents"
      description="Store, find, and manage organization documents. Files stay quarantined until an enabled security scanner marks them clean."
    >
      <section
        className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5"
        aria-labelledby="upload-heading"
      >
        <h2 id="upload-heading" className="text-base font-semibold">
          Upload documents
        </h2>
        <p className="mt-1 text-sm text-[var(--color-text-secondary)]">
          PDF, JPEG, PNG, or TIFF, up to 1 MB per file in this development configuration. The server
          enforces limits and checks file content. If local security scanning is disabled, uploaded
          files remain quarantined and cannot be previewed, downloaded, or processed.
        </p>
        {capabilitiesError ? (
          <p
            className="mt-3 rounded-lg bg-[var(--color-blocking-surface)] p-3 text-sm text-[var(--color-blocking-text)]"
            role="alert"
          >
            Upload access could not be checked. Refresh the page before adding files.
          </p>
        ) : !capabilitiesLoading && !canUploadDocuments ? (
          <p
            className="mt-3 rounded-lg bg-[var(--color-surface-subtle)] p-3 text-sm text-[var(--color-text-secondary)]"
            role="status"
          >
            Your organization role can view documents but cannot upload them.
          </p>
        ) : null}
        <div className="mt-4 max-w-sm">
          <label htmlFor="document-upload-category" className="mb-1 block text-sm font-medium">
            Optional category
          </label>
          <select
            id="document-upload-category"
            disabled={capabilitiesLoading || capabilitiesError !== null || !canUploadDocuments}
            value={uploadCategory}
            onChange={(event) => setUploadCategory(event.target.value)}
            className="w-full rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm disabled:opacity-60"
          >
            <option value="">Uncategorized</option>
            <option value="supplier_invoice">Supplier invoice</option>
            <option value="purchase_order">Purchase order</option>
            <option value="delivery_record">Delivery record</option>
            <option value="bank_statement">Bank statement</option>
            <option value="payment_receipt">Payment receipt</option>
            <option value="other">Other</option>
          </select>
          <p className="mt-1 text-xs text-[var(--color-text-muted)]">
            This is a user-selected label, not an automated classification.
          </p>
        </div>
        <div
          className={`mt-4 rounded-[var(--radius-md)] border-2 border-dashed p-6 text-center ${dragging ? "border-[var(--color-action)] bg-[var(--color-surface-subtle)]" : "border-[var(--color-border)]"}`}
          onDragOver={(event) => {
            event.preventDefault();
            if (canUploadDocuments && !capabilitiesLoading && !capabilitiesError) setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(event) => {
            event.preventDefault();
            setDragging(false);
            if (canUploadDocuments && !capabilitiesLoading && !capabilitiesError) {
              addFiles(event.dataTransfer.files);
            }
          }}
        >
          <p className="text-sm">Drop files here or choose files to upload.</p>
          <input
            ref={inputRef}
            className="sr-only"
            type="file"
            multiple
            accept={ACCEPT}
            aria-label="Choose documents"
            disabled={capabilitiesLoading || capabilitiesError !== null || !canUploadDocuments}
            onChange={(event) => addFiles(event.target.files)}
          />
          <button
            type="button"
            disabled={capabilitiesLoading || capabilitiesError !== null || !canUploadDocuments}
            onClick={() => inputRef.current?.click()}
            className="mt-3 rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Choose files
          </button>
        </div>
        {queue.length > 0 && (
          <div className="mt-4 space-y-3" aria-live="polite">
            {queue.map((item) => (
              <div key={item.id} className="rounded border border-[var(--color-border)] p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="break-all text-sm">
                    {item.file.name}{" "}
                    <span className="text-[var(--color-text-muted)]">
                      ({(item.file.size / 1024).toFixed(0)} KB)
                    </span>
                  </span>
                  <span
                    className={`rounded-full px-2 py-1 text-xs font-medium ${item.state === "failed" ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]" : item.state === "received" ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]" : "bg-[var(--color-surface-subtle)] text-[var(--color-text-secondary)]"}`}
                  >
                    {item.state === "received"
                      ? "Uploaded"
                      : item.state === "failed"
                        ? "Needs attention"
                        : item.state}
                  </span>
                  {item.state === "uploading" && (
                    <button
                      type="button"
                      onClick={() => activeUploads.current.get(item.id)?.abort()}
                      className="rounded border border-[var(--color-border)] px-2 py-1 text-xs"
                    >
                      Cancel upload
                    </button>
                  )}
                  {item.state !== "uploading" && (
                    <button
                      type="button"
                      onClick={() => removeQueueItem(item.id)}
                      className="rounded border border-[var(--color-border)] px-2 py-1 text-xs font-medium text-[var(--color-text-secondary)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                    >
                      Remove
                    </button>
                  )}
                </div>
                {(item.state === "uploading" || item.state === "received") && (
                  <progress
                    className="mt-2 w-full accent-[var(--color-action)]"
                    max={100}
                    value={item.progress}
                    aria-label={`${item.file.name} upload progress`}
                  />
                )}
                {item.message && (
                  <p className="mt-1 text-sm text-[var(--color-blocking-text)]" role="alert">
                    {item.message}
                  </p>
                )}
              </div>
            ))}
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                disabled={
                  !canUpload ||
                  uploading ||
                  capabilitiesLoading ||
                  Boolean(capabilitiesError) ||
                  !canUploadDocuments
                }
                onClick={() => void uploadQueued()}
                className="rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
              >
                {uploading ? "Uploading…" : "Upload queued files"}
              </button>
              <button
                type="button"
                disabled={!queue.some((item) => item.state === "received")}
                onClick={() =>
                  setQueue((current) => current.filter((item) => item.state !== "received"))
                }
                className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-4 py-2 text-sm"
              >
                Clear completed from queue
              </button>
            </div>
          </div>
        )}
      </section>

      <section className="mt-6" aria-labelledby="library-heading">
        <div className="mb-3 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h2 id="library-heading" className="text-base font-semibold">
              Document library
            </h2>
            <p className="text-sm text-[var(--color-text-secondary)]">
              {data ? `${data.total} document${data.total === 1 ? "" : "s"}` : ""}
            </p>
          </div>
          {capabilities.has("document.manage") && (
            <Link
              className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium"
              to={`/t/${orgSlug}/documents/trash`}
            >
              Recently deleted
            </Link>
          )}
          <div className="grid w-full gap-3 sm:grid-cols-2 xl:grid-cols-6">
            <label className="grid gap-1 text-sm font-medium">
              Search filename
              <input
                type="search"
                placeholder="Search documents"
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={searchInput}
                onChange={(event) => setSearchInput(event.target.value)}
                maxLength={128}
              />
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Category
              <select
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={categoryFilter}
                onChange={(event) => {
                  setOffset(0);
                  setCategoryFilter(event.target.value);
                }}
              >
                <option value="">All</option>
                <option value="supplier_invoice">Supplier invoice</option>
                <option value="purchase_order">Purchase order</option>
                <option value="delivery_record">Delivery record</option>
                <option value="bank_statement">Bank statement</option>
                <option value="payment_receipt">Payment receipt</option>
                <option value="other">Other</option>
              </select>
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Status
              <select
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={statusFilter}
                onChange={(event) => {
                  setOffset(0);
                  setStatusFilter(event.target.value);
                }}
              >
                <option value="">All</option>
                <option value="uploaded">Uploaded</option>
                <option value="processing">Processing</option>
                <option value="processing_failed">Processing failed</option>
                <option value="archived">Archived</option>
                <option value="ready">Ready</option>
              </select>
            </label>
            <label className="grid gap-1 text-sm font-medium">
              From (UTC)
              <input
                type="date"
                max={dateTo || undefined}
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={dateFrom}
                onChange={(event) => {
                  setOffset(0);
                  setDateFrom(event.target.value);
                }}
              />
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Through (UTC)
              <input
                type="date"
                min={dateFrom || undefined}
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={dateTo}
                onChange={(event) => {
                  setOffset(0);
                  setDateTo(event.target.value);
                }}
              />
            </label>
            <label className="grid gap-1 text-sm font-medium">
              Sort
              <select
                className="min-w-0 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 font-normal focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                value={sort}
                onChange={(event) => {
                  setOffset(0);
                  setSort(event.target.value);
                }}
              >
                <option value="created_at">Recent</option>
                <option value="filename">Filename</option>
                <option value="size">File size</option>
                <option value="status">Status</option>
              </select>
            </label>
            {hasActiveFilters && (
              <button
                type="button"
                onClick={clearFilters}
                className="self-end rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
              >
                Clear filters
              </button>
            )}
          </div>
        </div>
        {loading ? (
          <LoadingState label="Loading documents" />
        ) : error ? (
          <ErrorState
            title="Documents unavailable"
            description={error}
            onRetry={() => void loadDocuments()}
          />
        ) : data?.items.length ? (
          <>
            {capabilities.has("document.manage") && (
              <div className="mb-3 flex flex-wrap items-center gap-2 rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] p-3">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="checkbox"
                    aria-label="Select all documents on this page"
                    checked={
                      data.items.length > 0 &&
                      data.items.every((item) => selectedDocumentIds.includes(item.id))
                    }
                    onChange={(event) =>
                      setSelectedDocumentIds((current) =>
                        event.target.checked
                          ? [...new Set([...current, ...data.items.map((item) => item.id)])].slice(
                              0,
                              100,
                            )
                          : current.filter((id) => !data.items.some((item) => item.id === id)),
                      )
                    }
                  />
                  Select page
                </label>
                <span className="text-sm text-[var(--color-text-secondary)]">
                  {selectedDocumentIds.length} selected
                </span>
                <button
                  type="button"
                  disabled={bulkBusy || selectedDocumentIds.length === 0}
                  onClick={() => void runBulkAction("archive")}
                  className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium disabled:opacity-50"
                >
                  {bulkBusy ? "Updating…" : "Archive selected"}
                </button>
                <button
                  type="button"
                  disabled={bulkBusy || selectedDocumentIds.length === 0}
                  onClick={() => void runBulkAction("restore")}
                  className="rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium disabled:opacity-50"
                >
                  Restore selected
                </button>
                {bulkMessage && (
                  <p role="status" className="text-sm">
                    {bulkMessage}
                  </p>
                )}
              </div>
            )}
            <div className="overflow-x-auto rounded-[var(--radius-md)] border border-[var(--color-border)]">
              <table className="w-full min-w-[720px] text-left text-sm">
                <thead className="bg-[var(--color-surface-subtle)]">
                  <tr>
                    {capabilities.has("document.manage") && (
                      <th scope="col" className="p-3">
                        Select
                      </th>
                    )}
                    <th scope="col" className="p-3">
                      Filename
                    </th>
                    <th scope="col" className="p-3">
                      Category
                    </th>
                    <th scope="col" className="p-3">
                      Received
                    </th>
                    <th scope="col" className="p-3">
                      Size
                    </th>
                    <th scope="col" className="p-3">
                      Security
                    </th>
                    <th scope="col" className="p-3">
                      Status
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {data.items.map((document) => (
                    <tr key={document.id} className="border-t border-[var(--color-border)]">
                      {capabilities.has("document.manage") && (
                        <td className="p-3">
                          <input
                            type="checkbox"
                            aria-label={`Select ${document.original_filename}`}
                            checked={selectedDocumentIds.includes(document.id)}
                            onChange={(event) =>
                              setSelectedDocumentIds((current) =>
                                event.target.checked
                                  ? current.length >= 100
                                    ? current
                                    : [...current, document.id]
                                  : current.filter((id) => id !== document.id),
                              )
                            }
                          />
                        </td>
                      )}
                      <td className="p-3">
                        <Link
                          className="text-[var(--color-action)] underline"
                          to={`/t/${orgSlug}/documents/${document.id}`}
                        >
                          {document.original_filename}
                        </Link>
                      </td>
                      <td className="p-3">
                        {document.category?.replaceAll("_", " ") ?? "Uncategorized"}
                      </td>
                      <td className="p-3">{new Date(document.created_at).toLocaleDateString()}</td>
                      <td className="p-3">{(document.file_size_bytes / 1024).toFixed(0)} KB</td>
                      <td className="p-3 capitalize">{document.security_scan_status}</td>
                      <td className="p-3 capitalize">
                        {document.lifecycle_status.replaceAll("_", " ")}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="mt-3 flex justify-end gap-2">
              <button
                type="button"
                disabled={offset === 0}
                onClick={() => setOffset(Math.max(0, offset - 50))}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={offset + data.items.length >= data.total}
                onClick={() => setOffset(offset + 50)}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </>
        ) : (
          <EmptyState
            title={hasActiveFilters ? "No matching documents" : "No documents yet"}
            description={
              hasActiveFilters
                ? "Try changing or clearing the filters to see more documents."
                : "Uploaded files appear here. Files stay quarantined until a security scan clears them."
            }
            action={
              hasActiveFilters ? (
                <button
                  type="button"
                  onClick={clearFilters}
                  className="rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-medium hover:bg-[var(--color-surface-subtle)]"
                >
                  Clear filters
                </button>
              ) : undefined
            }
          />
        )}
      </section>
    </PageFrame>
  );
}

export function DocumentDetailPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const navigate = useNavigate();
  const {
    capabilities,
    loading: capabilitiesLoading,
    error: capabilitiesError,
  } = useOrganizationCapabilities();
  const [document, setDocument] = useState<DocumentRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [processing, setProcessing] = useState(false);
  const [category, setCategory] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [audit, setAudit] = useState<AuditEntry[]>([]);
  const [versions, setVersions] = useState<DocumentVersionRecord[]>([]);
  const [duplicateReviews, setDuplicateReviews] = useState<DuplicateReview[]>([]);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewLoading, setPreviewLoading] = useState(false);
  const [previewError, setPreviewError] = useState<string | null>(null);
  const canManageDocuments = capabilities.has("document.manage");
  const canProcessDocuments = capabilities.has("document.ocr");

  const load = useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      setAudit([]);
      setVersions([]);
      setDuplicateReviews([]);
      setPreviewUrl(null);
      setPreviewError(null);
      try {
        const response = await fetch(`/api/v1/documents/${documentId}`, {
          credentials: "include",
          signal,
        });
        if (!response.ok) throw new Error("Document unavailable.");
        const result = (await response.json()) as DocumentRecord;
        setDocument(result);
        setCategory(result.category ?? "");
        const auditResponse = await fetch(`/api/v1/documents/${documentId}/audit`, {
          credentials: "include",
          signal,
        });
        if (auditResponse.ok) setAudit((await auditResponse.json()) as AuditEntry[]);
        const [versionResponse, duplicateResponse] = await Promise.all([
          fetch(`/api/v1/documents/${documentId}/versions`, { credentials: "include", signal }),
          fetch(`/api/v1/documents/${documentId}/duplicates`, { credentials: "include", signal }),
        ]);
        if (versionResponse.ok)
          setVersions((await versionResponse.json()) as DocumentVersionRecord[]);
        if (duplicateResponse.ok)
          setDuplicateReviews((await duplicateResponse.json()) as DuplicateReview[]);
        setError(null);
      } catch (cause) {
        if (!signal?.aborted) {
          setError(cause instanceof Error ? cause.message : "Document unavailable.");
        }
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [documentId],
  );

  useEffect(() => {
    const controller = new AbortController();
    void load(controller.signal);
    return () => controller.abort();
  }, [load]);

  useEffect(() => {
    return () => {
      if (previewUrl) URL.revokeObjectURL(previewUrl);
    };
  }, [previewUrl]);

  async function openPreview() {
    if (!document || document.security_scan_status !== "clean") return;
    setPreviewLoading(true);
    setPreviewError(null);
    try {
      const response = await fetch(`/api/v1/documents/${document.id}/download`, {
        credentials: "include",
      });
      if (!response.ok) {
        const problem = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(problem.detail ?? "The document preview could not be loaded.");
      }
      const downloaded = await response.blob();
      const preview = new Blob([downloaded], { type: document.content_type });
      setPreviewUrl(URL.createObjectURL(preview));
    } catch (cause) {
      setPreviewError(
        cause instanceof Error ? cause.message : "The document preview could not be loaded.",
      );
    } finally {
      setPreviewLoading(false);
    }
  }

  async function saveCategory() {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}`, {
        method: "PATCH",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ category: category || null }),
      });
      if (!response.ok)
        throw new Error(
          response.status === 403
            ? "You do not have permission to change metadata."
            : "Metadata could not be saved.",
        );
      setDocument((await response.json()) as DocumentRecord);
      setMessage("Category saved.");
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Metadata could not be saved.");
    } finally {
      setSaving(false);
    }
  }

  async function uploadVersion(file: File | undefined) {
    if (!file) return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    setMessage(null);
    const body = new FormData();
    body.set("file", file);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/versions`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrf, "Idempotency-Key": crypto.randomUUID() },
        body,
      });
      if (!response.ok) {
        const problem = (await response.json().catch(() => ({}))) as { detail?: string };
        throw new Error(problem.detail ?? "The new version could not be uploaded.");
      }
      setMessage("New version added. It remains unavailable until it passes security scanning.");
      await load();
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "The new version could not be uploaded.");
    } finally {
      setSaving(false);
    }
  }

  async function reviewDuplicate(reviewId: string, decision: "duplicate" | "distinct") {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/duplicates/${reviewId}`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
        body: JSON.stringify({ decision }),
      });
      if (!response.ok) throw new Error("The duplicate decision could not be saved.");
      setMessage(
        decision === "duplicate"
          ? "Duplicate confirmed and archived."
          : "Files marked as distinct.",
      );
      await load();
    } catch (cause) {
      setMessage(
        cause instanceof Error ? cause.message : "The duplicate decision could not be saved.",
      );
    } finally {
      setSaving(false);
    }
  }

  async function archiveDocument() {
    if (
      !window.confirm("Archive this document from the active library? Its original is preserved.")
    )
      return;
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/archive`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrf },
      });
      if (!response.ok)
        throw new Error(
          response.status === 403
            ? "You do not have permission to archive this document."
            : "Document could not be archived.",
        );
      setDocument((await response.json()) as DocumentRecord);
      setMessage("Document archived.");
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Document could not be archived.");
    } finally {
      setSaving(false);
    }
  }

  async function restoreDocument() {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    setMessage(null);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}/restore`, {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": csrf },
      });
      if (!response.ok)
        throw new Error(
          response.status === 403
            ? "You do not have permission to restore this document."
            : "Document could not be restored.",
        );
      setDocument((await response.json()) as DocumentRecord);
      setMessage("Document restored to the active library.");
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Document could not be restored.");
    } finally {
      setSaving(false);
    }
  }

  async function deleteDocument() {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setSaving(true);
    try {
      const response = await fetch(`/api/v1/documents/${documentId}`, {
        method: "DELETE",
        credentials: "include",
        headers: { "X-CSRF-Token": csrf },
      });
      if (!response.ok) throw new Error("The document could not be moved to Recently deleted.");
      navigate(`/t/${orgSlug}/documents/trash`);
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "The document could not be deleted.");
    } finally {
      setSaving(false);
    }
  }

  async function startOCRProcessing() {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    setProcessing(true);
    setMessage(null);
    try {
      const idempotencyKey = crypto.randomUUID();
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/process`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf,
          "Idempotency-Key": idempotencyKey,
        },
        body: JSON.stringify({ idempotency_key: idempotencyKey, force_reprocess: false }),
      });
      if (!response.ok) {
        const err = await response
          .json()
          .catch(() => ({ detail: "Failed to start OCR processing" }));
        throw new Error(err.detail || "Failed to start OCR processing");
      }
      const result = (await response.json()) as { job_id: string; status: string; message: string };
      setMessage(`OCR processing started (job ${result.job_id.slice(0, 8)}…)`);
      // Navigate to the OCR processing page
      navigate(`/t/${orgSlug}/documents/${documentId}/ocr`);
    } catch (cause) {
      setMessage(cause instanceof Error ? cause.message : "Failed to start OCR processing");
    } finally {
      setProcessing(false);
    }
  }

  if (loading) return <LoadingState label="Loading document" />;
  if (error || !document)
    return (
      <ErrorState
        title="Document unavailable"
        description={error ?? undefined}
        onRetry={() => void load()}
      />
    );
  const canPreview =
    document.content_type === "application/pdf" ||
    document.content_type === "image/jpeg" ||
    document.content_type === "image/png";
  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: document.original_filename },
      ]}
      title={document.original_filename}
      description="Review file details, security status, user-managed category, and recorded activity."
    >
      <div className="grid gap-6 lg:grid-cols-2">
        <section className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h2 className="font-semibold">Original file</h2>
          <dl className="mt-4 grid grid-cols-[auto_1fr] gap-x-4 gap-y-3 text-sm">
            <dt className="text-[var(--color-text-secondary)]">Type</dt>
            <dd>{document.content_type}</dd>
            <dt className="text-[var(--color-text-secondary)]">Size</dt>
            <dd>{document.file_size_bytes.toLocaleString()} bytes</dd>
            <dt className="text-[var(--color-text-secondary)]">Received</dt>
            <dd>
              {new Intl.DateTimeFormat(undefined, {
                dateStyle: "medium",
                timeStyle: "short",
              }).format(new Date(document.created_at))}
            </dd>
            <dt className="text-[var(--color-text-secondary)]">Storage lifecycle</dt>
            <dd className="capitalize">{document.lifecycle_status.replaceAll("_", " ")}</dd>
            <dt className="text-[var(--color-text-secondary)]">Security scan</dt>
            <dd>
              <span
                className={`rounded-full px-2 py-1 text-xs font-semibold ${document.security_scan_status === "clean" ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]" : document.security_scan_status === "rejected" ? "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]" : "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]"}`}
              >
                {document.security_scan_status}
              </span>
            </dd>
            <dt className="text-[var(--color-text-secondary)]">Processing</dt>
            <dd>{document.processing_status ?? "Not started"}</dd>
          </dl>
          {document.security_scan_status === "clean" &&
            canProcessDocuments &&
            document.processing_status !== "completed" &&
            document.processing_status !== "review_required" && (
              <div className="mt-5 flex gap-3">
                <button
                  type="button"
                  disabled={processing}
                  onClick={startOCRProcessing}
                  className="rounded-[var(--radius-md)] bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
                >
                  {processing ? "Starting…" : "Process with TruthOCR"}
                </button>
                <a
                  className="mt-0 inline-block rounded border border-[var(--color-border)] px-4 py-2 text-sm"
                  href={`/t/${orgSlug}/documents/${document.id}/ocr`}
                >
                  View OCR Status
                </a>
              </div>
            )}
          {document.security_scan_status === "clean" &&
            !capabilitiesLoading &&
            capabilitiesError && (
              <p className="mt-4 text-sm text-[var(--color-blocking-text)]" role="alert">
                TruthOCR permissions could not be checked.
              </p>
            )}
          {document.security_scan_status === "clean" &&
            !capabilitiesLoading &&
            !capabilitiesError &&
            !canProcessDocuments && (
              <p className="mt-4 text-sm text-[var(--color-text-secondary)]">
                Your organization role does not include permission to start TruthOCR processing.
              </p>
            )}
          {document.security_scan_status === "clean" ? (
            <>
              <div className="mt-5 flex flex-wrap gap-2">
                {canPreview && (
                  <button
                    type="button"
                    disabled={previewLoading}
                    onClick={() => void openPreview()}
                    className="rounded-lg bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-60"
                  >
                    {previewLoading
                      ? "Loading preview…"
                      : previewUrl
                        ? "Reload preview"
                        : "Preview file"}
                  </button>
                )}
                <a
                  className="inline-flex items-center rounded-lg border border-[var(--color-border)] px-4 py-2 text-sm font-medium hover:bg-[var(--color-surface-subtle)]"
                  href={`/api/v1/documents/${document.id}/download`}
                >
                  Download original
                </a>
              </div>
              {previewError && (
                <p className="mt-3 text-sm text-[var(--color-blocking-text)]" role="alert">
                  {previewError}
                </p>
              )}
              {!canPreview && (
                <p className="mt-3 text-xs text-[var(--color-text-secondary)]">
                  This format cannot be previewed in the browser. You can download it after the
                  security scan is clean.
                </p>
              )}
              {previewUrl && canPreview && (
                <div className="mt-4 overflow-hidden rounded-lg border border-[var(--color-border)]">
                  <div className="flex items-center justify-between border-b border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-3 py-2">
                    <p className="text-sm font-medium">Secure preview</p>
                    <button
                      type="button"
                      onClick={() => setPreviewUrl(null)}
                      className="rounded px-2 py-1 text-xs font-medium underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                    >
                      Close preview
                    </button>
                  </div>
                  {document.content_type === "application/pdf" ? (
                    <iframe
                      title={`Preview of ${document.original_filename}`}
                      src={previewUrl}
                      sandbox="allow-same-origin"
                      className="h-[min(70vh,720px)] w-full bg-white"
                    />
                  ) : (
                    <img
                      src={previewUrl}
                      alt={`Preview of ${document.original_filename}`}
                      className="mx-auto max-h-[70vh] max-w-full object-contain"
                    />
                  )}
                </div>
              )}
            </>
          ) : (
            <p
              className="mt-5 rounded border border-[var(--color-border)] p-3 text-sm"
              role="status"
            >
              Preview and download are disabled until a security scanner has cleared this file.
            </p>
          )}
        </section>
        <section className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
          <h2 className="font-semibold">User-managed category and lifecycle</h2>
          {capabilitiesLoading ? (
            <p className="mt-4 text-sm text-[var(--color-text-secondary)]">
              Checking document permissions…
            </p>
          ) : capabilitiesError ? (
            <p className="mt-4 text-sm text-[var(--color-blocking-text)]" role="alert">
              {capabilitiesError}
            </p>
          ) : canManageDocuments ? (
            <>
              <label className="mt-4 block text-sm">
                Category
                <select
                  className="mt-1 block w-full rounded border border-[var(--color-border)] bg-[var(--color-surface)] p-2"
                  value={category}
                  onChange={(event) => setCategory(event.target.value)}
                >
                  <option value="">Uncategorized</option>
                  <option value="supplier_invoice">Supplier invoice</option>
                  <option value="purchase_order">Purchase order</option>
                  <option value="delivery_record">Delivery record</option>
                  <option value="bank_statement">Bank statement</option>
                  <option value="payment_receipt">Payment receipt</option>
                  <option value="other">Other</option>
                </select>
              </label>
              <button
                type="button"
                disabled={saving || category === (document.category ?? "")}
                onClick={() => void saveCategory()}
                className="mt-3 rounded bg-[var(--color-action)] px-4 py-2 text-sm font-semibold text-[var(--color-action-text)] disabled:opacity-50"
              >
                {saving ? "Saving…" : "Save category"}
              </button>
              {document.lifecycle_status !== "archived" && (
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void archiveDocument()}
                  className="ml-2 mt-3 rounded border border-[var(--color-border)] px-4 py-2 text-sm disabled:opacity-50"
                >
                  Archive
                </button>
              )}
              {document.lifecycle_status === "archived" && (
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void restoreDocument()}
                  className="ml-2 mt-3 rounded border border-[var(--color-border)] px-4 py-2 text-sm disabled:opacity-50"
                >
                  {saving ? "Restoring…" : "Restore to library"}
                </button>
              )}
              {document.lifecycle_status !== "archived" && (
                <label className="ml-2 mt-3 inline-flex cursor-pointer rounded border border-[var(--color-border)] px-4 py-2 text-sm">
                  {saving ? "Uploading version…" : "Upload new version"}
                  <input
                    className="sr-only"
                    type="file"
                    accept={ACCEPT}
                    disabled={saving}
                    onChange={(event) => {
                      void uploadVersion(event.target.files?.[0]);
                      event.target.value = "";
                    }}
                  />
                </label>
              )}
              {document.lifecycle_status !== "deleted" && (
                <button
                  type="button"
                  disabled={saving}
                  onClick={() => void deleteDocument()}
                  className="ml-2 mt-3 rounded border border-[var(--color-blocking-text)] px-4 py-2 text-sm text-[var(--color-blocking-text)] disabled:opacity-50"
                >
                  Move to Recently deleted
                </button>
              )}
            </>
          ) : (
            <p className="mt-4 text-sm text-[var(--color-text-secondary)]">
              Category: {document.category?.replaceAll("_", " ") ?? "Uncategorized"}. Your role can
              view this document but cannot change its metadata or lifecycle.
            </p>
          )}
          {message && (
            <p role="status" className="mt-3 text-sm">
              {message}
            </p>
          )}
          <p className="mt-4 text-xs text-[var(--color-text-secondary)]">
            A user-selected category is not an automated or verified classification.
          </p>
        </section>
      </div>
      <section className="mt-6 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
        <h2 className="font-semibold">Version history</h2>
        {versions.length ? (
          <ol className="mt-3 divide-y divide-[var(--color-border)]">
            {versions.map((version) => (
              <li
                key={version.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 text-sm"
              >
                <div>
                  <p className="font-medium">
                    Version {version.version_number}: {version.original_filename}
                  </p>
                  <p className="text-xs text-[var(--color-text-secondary)]">
                    {version.file_size_bytes.toLocaleString()} bytes ·{" "}
                    {version.security_scan_status} · {new Date(version.created_at).toLocaleString()}
                  </p>
                </div>
                {version.security_scan_status === "clean" ? (
                  <a
                    className="text-[var(--color-action)] underline"
                    href={`/api/v1/documents/${document.id}/versions/${version.id}/download`}
                  >
                    Download version
                  </a>
                ) : (
                  <span className="text-xs text-[var(--color-text-secondary)]">
                    Download locked until scan clears
                  </span>
                )}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 text-sm text-[var(--color-text-secondary)]">
            No version records are available.
          </p>
        )}
      </section>
      {duplicateReviews.length > 0 && (
        <section className="mt-6 rounded-[var(--radius-md)] border border-[var(--color-warning-text)] bg-[var(--color-surface)] p-5">
          <h2 className="font-semibold">Duplicate review</h2>
          <ul className="mt-3 divide-y divide-[var(--color-border)]">
            {duplicateReviews.map((review) => (
              <li key={review.id} className="py-3">
                <p className="text-sm">
                  Same file content as{" "}
                  <Link
                    className="text-[var(--color-action)] underline"
                    to={`/t/${orgSlug}/documents/${review.candidate_document_id}`}
                  >
                    {review.candidate_filename}
                  </Link>
                  .
                  {review.status === "reviewed"
                    ? ` Decision: ${review.decision}.`
                    : " Review the match before continuing."}
                </p>
                {review.status === "pending" && canManageDocuments && (
                  <div className="mt-2 flex gap-2">
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => void reviewDuplicate(review.id, "duplicate")}
                      className="rounded border border-[var(--color-border)] px-3 py-1.5 text-sm disabled:opacity-50"
                    >
                      Confirm duplicate and archive
                    </button>
                    <button
                      type="button"
                      disabled={saving}
                      onClick={() => void reviewDuplicate(review.id, "distinct")}
                      className="rounded border border-[var(--color-border)] px-3 py-1.5 text-sm disabled:opacity-50"
                    >
                      Keep as separate document
                    </button>
                  </div>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}
      <section className="mt-6 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
        <h2 className="font-semibold">Document activity</h2>
        {audit.length ? (
          <ol className="mt-3 divide-y divide-[var(--color-border)]">
            {audit.map((entry, index) => (
              <li key={`${entry.correlation_id}-${index}`} className="py-3 text-sm">
                <span className="font-medium">{entry.event_type.replaceAll(".", " ")}</span>
                <span className="ml-2 text-[var(--color-text-secondary)]">
                  {new Date(entry.occurred_at).toLocaleString()}
                </span>
                {entry.reason_code && (
                  <p className="mt-1 text-xs text-[var(--color-text-secondary)]">
                    {entry.reason_code}
                  </p>
                )}
              </li>
            ))}
          </ol>
        ) : (
          <p className="mt-3 text-sm text-[var(--color-text-secondary)]">
            No activity is recorded for this document.
          </p>
        )}
      </section>
    </PageFrame>
  );
}

export function DocumentTrashPage() {
  const { orgSlug = "" } = useParams();
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const response = await fetch("/api/v1/documents/trash?limit=100&offset=0", {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Recently deleted documents are unavailable.");
      const result = (await response.json()) as ListResponse;
      setDocuments(result.items);
      setMessage(null);
    } catch (cause) {
      setMessage(
        cause instanceof Error ? cause.message : "Recently deleted documents are unavailable.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => void load(), [load]);

  async function restore(documentId: string) {
    const csrf = readCsrfToken();
    if (!csrf) {
      setMessage("Your session could not be verified. Reload and try again.");
      return;
    }
    const response = await fetch(`/api/v1/documents/${documentId}/restore-deleted`, {
      method: "POST",
      credentials: "include",
      headers: { "X-CSRF-Token": csrf },
    });
    if (!response.ok) {
      setMessage("The document could not be restored.");
      return;
    }
    setMessage("Document restored to the archived library.");
    await load();
  }

  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "Recently deleted" },
      ]}
      title="Recently deleted"
      description="Soft deleted files can be restored. Their stored bytes remain protected by the normal security scan gate."
    >
      {message && (
        <p role="status" className="mb-4 text-sm">
          {message}
        </p>
      )}
      {loading ? (
        <LoadingState label="Loading recently deleted documents" />
      ) : documents.length ? (
        <ul className="divide-y divide-[var(--color-border)] rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)]">
          {documents.map((document) => (
            <li key={document.id} className="flex flex-wrap items-center justify-between gap-3 p-4">
              <div>
                <p className="font-medium">{document.original_filename}</p>
                <p className="text-xs text-[var(--color-text-secondary)]">
                  {document.security_scan_status} · {new Date(document.created_at).toLocaleString()}
                </p>
              </div>
              <button
                type="button"
                onClick={() => void restore(document.id)}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm"
              >
                Restore
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <EmptyState
          title="Trash is empty"
          description="Deleted documents will appear here and can be restored."
        />
      )}
    </PageFrame>
  );
}
