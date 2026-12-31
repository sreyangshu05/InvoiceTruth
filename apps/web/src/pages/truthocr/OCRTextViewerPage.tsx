import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router";

import { EmptyState, ErrorState, LoadingState } from "@/components/feedback";
import { PageFrame } from "@/components/layout";

interface ExtractedTextPage {
  page_number: number;
  text_content: string;
  extraction_method: "ocr" | "embedded" | "hybrid";
  provider: string;
  confidence: number | null;
  bbox_data: Record<string, unknown> | null;
  language: string | null;
  character_count: number;
  created_at: string;
}

interface ExtractedTextResponse {
  items: ExtractedTextPage[];
  total: number;
  limit: number;
  offset: number;
}

const METHOD_LABELS: Record<string, string> = {
  ocr: "OCR",
  embedded: "Embedded Text",
  hybrid: "Hybrid (OCR + Embedded)",
};

const METHOD_COLORS: Record<string, string> = {
  ocr: "bg-[var(--color-action)]/10 text-[var(--color-action)]",
  embedded: "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]",
  hybrid: "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]",
};

export function OCRTextViewerPage() {
  const { documentId = "", orgSlug = "" } = useParams();
  const [data, setData] = useState<ExtractedTextResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [selectedPage, setSelectedPage] = useState<number | null>(null);
  const [limit, setLimit] = useState(20);
  const [offset, setOffset] = useState(0);

  const loadText = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({ limit: String(limit), offset: String(offset) });
      const response = await fetch(`/api/v1/documents/${documentId}/ocr/text?${params}`, {
        credentials: "include",
      });
      if (!response.ok) {
        if (response.status === 404) throw new Error("No OCR text available for this document");
        throw new Error("Failed to load OCR text");
      }
      const result = (await response.json()) as ExtractedTextResponse;
      setData(result);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Failed to load OCR text");
    } finally {
      setLoading(false);
    }
  }, [documentId, limit, offset]);

  useEffect(() => {
    loadText();
  }, [loadText]);

  const totalPages = data?.total ?? 0;
  const hasNextPage = offset + limit < totalPages;
  const hasPrevPage = offset > 0;

  const filteredItems = searchQuery
    ? (data?.items.filter((item) =>
        item.text_content.toLowerCase().includes(searchQuery.toLowerCase()),
      ) ?? [])
    : (data?.items ?? []);

  const highlightedText = (text: string) => {
    if (!searchQuery) return <span>{text}</span>;
    const parts = text.split(
      new RegExp(`(${searchQuery.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi"),
    );
    return (
      <span>
        {parts.map((part, i) =>
          part.toLowerCase() === searchQuery.toLowerCase() ? (
            <mark key={i} className="bg-[var(--color-warning-surface)]/30 px-0.5 rounded">
              {part}
            </mark>
          ) : (
            <span key={i}>{part}</span>
          ),
        )}
      </span>
    );
  };

  if (loading) return <LoadingState label="Loading OCR text" />;
  if (error || !data)
    return (
      <ErrorState
        title="OCR text unavailable"
        description={error ?? undefined}
        onRetry={() => loadText()}
      />
    );

  return (
    <PageFrame
      breadcrumb={[
        { label: "Documents", to: `/t/${orgSlug}/documents` },
        { label: "OCR Processing", to: `/t/${orgSlug}/documents/${documentId}/ocr` },
        { label: "OCR Text" },
      ]}
      title="OCR Text Viewer"
      description="Review extracted text with source references and quality indicators"
    >
      <div className="flex flex-col gap-6">
        {/* Toolbar */}
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-semibold">OCR Text — {data?.total ?? 0} page(s)</h2>
            <span className="text-sm text-[var(--color-text-secondary)]">
              Extraction: {data?.items[0]?.extraction_method ?? "—"}
            </span>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-2 text-sm">
              Search loaded pages:
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search in extracted text…"
                className="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 w-64"
              />
            </label>
            <select
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
              className="rounded border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm"
            >
              <option value={10}>10 per page</option>
              <option value={20}>20 per page</option>
              <option value={50}>50 per page</option>
            </select>
          </div>
        </div>

        {/* Page List */}
        <div className="rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)]">
          {filteredItems.length === 0 ? (
            <EmptyState
              title="No pages found"
              description={searchQuery ? "No pages match your search" : "No OCR text available"}
            />
          ) : (
            <div className="divide-y divide-[var(--color-border)]">
              {filteredItems.map((page) => (
                <article
                  key={page.page_number}
                  className={`p-4 hover:bg-[var(--color-surface-subtle)] transition-colors ${
                    selectedPage === page.page_number ? "bg-[var(--color-action)]/5" : ""
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-4 mb-3">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="font-mono text-lg font-semibold">
                        Page {page.page_number}
                      </span>
                      <span
                        className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${METHOD_COLORS[page.extraction_method]}`}
                      >
                        {METHOD_LABELS[page.extraction_method]}
                      </span>
                      {page.confidence !== null && (
                        <span
                          className={`inline-flex items-center px-2 py-1 rounded text-xs font-medium ${
                            page.confidence! >= 0.9
                              ? "bg-[var(--color-verified-surface)] text-[var(--color-verified-text)]"
                              : page.confidence! >= 0.7
                                ? "bg-[var(--color-warning-surface)] text-[var(--color-warning-text)]"
                                : "bg-[var(--color-blocking-surface)] text-[var(--color-blocking-text)]"
                          }`}
                        >
                          Confidence: {(page.confidence! * 100).toFixed(0)}%
                        </span>
                      )}
                      {page.language && (
                        <span className="text-xs text-[var(--color-text-secondary)]">
                          Language: {page.language}
                        </span>
                      )}
                      <span className="text-xs text-[var(--color-text-secondary)]">
                        {page.character_count.toLocaleString()} chars
                      </span>
                    </div>
                    <button
                      type="button"
                      aria-expanded={selectedPage === page.page_number}
                      aria-label={`${selectedPage === page.page_number ? "Collapse" : "Expand"} text for page ${page.page_number}`}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedPage((p) => (p === page.page_number ? null : page.page_number));
                      }}
                      className="text-sm text-[var(--color-action)] hover:underline"
                    >
                      {selectedPage === page.page_number ? "Collapse" : "Expand"}
                    </button>
                  </div>
                  {selectedPage === page.page_number && (
                    <div className="rounded-[var(--radius-md)] bg-[var(--color-surface-subtle)] p-4 font-mono text-sm whitespace-pre-wrap overflow-x-auto">
                      {highlightedText(page.text_content)}
                    </div>
                  )}
                </article>
              ))}
            </div>
          )}
        </div>

        {/* Pagination */}
        {totalPages > 0 && (
          <div className="flex items-center justify-between">
            <p className="text-sm text-[var(--color-text-secondary)]">
              Showing {offset + 1}–{Math.min(offset + limit, totalPages)} of {totalPages} pages
            </p>
            <div className="flex gap-2">
              <button
                type="button"
                disabled={!hasPrevPage}
                onClick={() => setOffset(Math.max(0, offset - limit))}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm disabled:opacity-50"
              >
                Previous
              </button>
              <button
                type="button"
                disabled={!hasNextPage}
                onClick={() => setOffset(offset + limit)}
                className="rounded border border-[var(--color-border)] px-3 py-2 text-sm disabled:opacity-50"
              >
                Next
              </button>
            </div>
          </div>
        )}

        {/* Expanded Page View */}
        {selectedPage && data && (
          <section className="mt-6 rounded-[var(--radius-lg)] border border-[var(--color-border)] bg-[var(--color-surface)] p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold">Page {selectedPage} — Full Text</h3>
              <button
                type="button"
                onClick={() => setSelectedPage(null)}
                className="text-sm text-[var(--color-action)] hover:underline"
              >
                Close
              </button>
            </div>
            <div className="rounded-[var(--radius-md)] bg-[var(--color-surface-subtle)] p-4 font-mono text-sm whitespace-pre-wrap overflow-x-auto max-h-96 overflow-y-auto">
              {highlightedText(
                data.items.find((p) => p.page_number === selectedPage)?.text_content ?? "",
              )}
            </div>
          </section>
        )}
      </div>
    </PageFrame>
  );
}
