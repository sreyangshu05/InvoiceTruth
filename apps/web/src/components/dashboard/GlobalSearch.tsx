import { useState, type FormEvent } from "react";
import { Link } from "react-router";

type SearchResult = {
  id: string;
  kind: "document" | "entity" | "purchase_order" | "invoice" | "obligation" | "payment" | "task";
  title: string;
  description: string;
};

type SearchState = "idle" | "loading" | "ready" | "error";

function resultHref(result: SearchResult, orgSlug: string) {
  switch (result.kind) {
    case "document":
      return `/t/${orgSlug}/documents/${result.id}`;
    case "entity":
      return `/t/${orgSlug}/entities/${result.id}`;
    case "purchase_order":
      return `/t/${orgSlug}/procurement?purchaseOrder=${encodeURIComponent(result.id)}`;
    case "obligation":
      return `/t/${orgSlug}/payments/obligations/${result.id}`;
    case "payment":
      return `/t/${orgSlug}/payments/records/${result.id}`;
    case "task":
      return `/t/${orgSlug}/workflows?tab=tasks&task=${encodeURIComponent(result.id)}`;
    case "invoice":
      return `/t/${orgSlug}/procurement?invoice=${encodeURIComponent(result.id)}`;
  }
}

export function GlobalSearch({ orgSlug }: { orgSlug: string }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [state, setState] = useState<SearchState>("idle");
  const [message, setMessage] = useState<string | null>(null);

  const search = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const value = query.trim();
    if (value.length < 2) {
      setState("error");
      setMessage("Enter at least two characters to search the workspace.");
      setResults([]);
      return;
    }
    setState("loading");
    setMessage(null);
    try {
      const response = await fetch(`/api/v1/search?query=${encodeURIComponent(value)}&limit=5`, {
        credentials: "include",
      });
      if (!response.ok) throw new Error("Workspace search is unavailable. Try again.");
      const data = (await response.json()) as { items: SearchResult[] };
      setResults(data.items);
      setState("ready");
      setMessage(
        data.items.length
          ? `${data.items.length} workspace search result${data.items.length === 1 ? "" : "s"} available.`
          : "No matching workspace records were found.",
      );
    } catch (cause) {
      setResults([]);
      setState("error");
      setMessage(cause instanceof Error ? cause.message : "Workspace search is unavailable.");
    }
  };

  return (
    <div className="relative w-full max-w-xl">
      <form onSubmit={(event) => void search(event)} role="search" className="flex gap-2">
        <label htmlFor="workspace-search" className="sr-only">
          Search workspace records in {orgSlug}
        </label>
        <input
          id="workspace-search"
          type="search"
          value={query}
          onChange={(event) => {
            setQuery(event.target.value);
            setResults([]);
            setMessage(null);
            setState("idle");
          }}
          onKeyDown={(event) => {
            if (event.key === "Escape") {
              setResults([]);
              setMessage(null);
              setState("idle");
            }
          }}
          placeholder="Search workspace…"
          autoComplete="off"
          aria-describedby="workspace-search-status"
          className="min-w-0 flex-1 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
        />
        <button
          type="submit"
          disabled={state === "loading"}
          className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] disabled:opacity-60"
        >
          {state === "loading" ? "Searching…" : "Search"}
        </button>
      </form>
      <div id="workspace-search-status" aria-live="polite" role="status" className="sr-only">
        {message ?? (state === "loading" ? "Searching workspace records." : "")}
      </div>
      {(results.length > 0 || (message && state !== "idle" && state !== "loading")) && (
        <div
          role="region"
          aria-label="Workspace search results"
          className="absolute left-0 right-0 top-full z-40 mt-1 max-h-80 overflow-y-auto rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] shadow-lg"
        >
          {results.length > 0 ? (
            <ul
              aria-label="Workspace search results"
              className="divide-y divide-[var(--color-border)]"
            >
              {results.map((result) => (
                <li key={`${result.kind}:${result.id}`}>
                  <Link
                    to={resultHref(result, orgSlug)}
                    onClick={() => {
                      setResults([]);
                      setMessage(null);
                      setState("idle");
                    }}
                    className="block px-3 py-2 hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-[var(--color-focus)]"
                  >
                    <span className="block truncate text-sm font-medium">{result.title}</span>
                    <span className="block text-xs capitalize text-[var(--color-text-muted)]">
                      {result.kind} · {result.description}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          ) : (
            <p className="px-3 py-2 text-sm text-[var(--color-text-secondary)]">{message}</p>
          )}
        </div>
      )}
    </div>
  );
}
