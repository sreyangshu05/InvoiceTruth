import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { DocumentDetailPage, DocumentHubPage } from "@/pages/documenthub/DocumentHubPage";

vi.mock("@/contexts/useOrganization", () => ({
  useOrganization: () => ({
    activeOrganization: { id: "org-a", name: "Acme", slug: "acme" },
  }),
}));

vi.mock("@/contexts/useOrganizationCapabilities", () => ({
  useOrganizationCapabilities: () => ({
    capabilities: new Set(["document.read", "document.upload", "document.manage", "document.ocr"]),
    loading: false,
    error: null,
  }),
}));

describe("DocumentHub library", () => {
  beforeEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("loads organization-scoped records from the API and presents quarantine honestly", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({
        total: 1,
        limit: 50,
        offset: 0,
        items: [
          {
            id: "doc-1",
            original_filename: "invoice.pdf",
            security_scan_status: "quarantined",
            content_type: "application/pdf",
            file_size_bytes: 1200,
            category: null,
            lifecycle_status: "uploaded",
            processing_status: null,
            created_at: "2026-12-03T00:00:00Z",
          },
        ],
      }),
    } as Response);

    render(
      <MemoryRouter initialEntries={["/t/acme/documents"]}>
        <Routes>
          <Route path="/t/:orgSlug/documents" element={<DocumentHubPage />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByRole("link", { name: "invoice.pdf" })).toBeInTheDocument();
    expect(screen.getByText("quarantined")).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Filename" })).toHaveAttribute("scope", "col");
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/documents?limit=50&offset=0",
      expect.objectContaining({ credentials: "include" }),
    );
  });

  it("uses server-side filename search", async () => {
    const fetchMock = vi.spyOn(globalThis, "fetch").mockResolvedValue({
      ok: true,
      json: async () => ({ items: [], total: 0, limit: 50, offset: 0 }),
    } as Response);
    render(
      <MemoryRouter initialEntries={["/t/acme/documents"]}>
        <Routes>
          <Route path="/t/:orgSlug/documents" element={<DocumentHubPage />} />
        </Routes>
      </MemoryRouter>,
    );
    const search = await screen.findByLabelText("Search filename");
    fireEvent.change(search, { target: { value: "invoice" } });
    await waitFor(() =>
      expect(fetchMock).toHaveBeenLastCalledWith(
        "/api/v1/documents?limit=50&offset=0&search=invoice",
        expect.objectContaining({ credentials: "include" }),
      ),
    );
  });

  it("archives selected documents with the CSRF-protected bulk endpoint", async () => {
    document.cookie = "invoicetruth_session_csrf=test-csrf; path=/";
    const row = {
      id: "doc-1",
      original_filename: "invoice.pdf",
      security_scan_status: "quarantined",
      content_type: "application/pdf",
      file_size_bytes: 1200,
      category: null,
      lifecycle_status: "uploaded",
      processing_status: null,
      created_at: "2026-12-03T00:00:00Z",
    };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      if (String(input) === "/api/v1/documents/bulk") {
        return {
          ok: true,
          json: async () => ({ results: [{ document_id: "doc-1", status: "completed" }] }),
        } as Response;
      }
      return {
        ok: true,
        json: async () => ({ items: [row], total: 1, limit: 50, offset: 0 }),
      } as Response;
    });

    render(
      <MemoryRouter initialEntries={["/t/acme/documents"]}>
        <Routes>
          <Route path="/t/:orgSlug/documents" element={<DocumentHubPage />} />
        </Routes>
      </MemoryRouter>,
    );
    fireEvent.click(await screen.findByRole("checkbox", { name: "Select invoice.pdf" }));
    fireEvent.click(screen.getByRole("button", { name: "Archive selected" }));
    expect(await screen.findByText("1 document archived.")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/documents/bulk",
      expect.objectContaining({
        method: "POST",
        headers: { "Content-Type": "application/json", "X-CSRF-Token": "test-csrf" },
        body: JSON.stringify({ action: "archive", document_ids: ["doc-1"] }),
      }),
    );
  });
});

describe("Document detail lifecycle actions", () => {
  beforeEach(() => {
    cleanup();
    vi.restoreAllMocks();
    document.cookie = "invoicetruth_session_csrf=test-csrf; path=/";
  });

  it("restores an archived document through the CSRF-protected tenant API", async () => {
    const archived = {
      id: "doc-archived",
      original_filename: "archived.pdf",
      security_scan_status: "quarantined",
      content_type: "application/pdf",
      file_size_bytes: 1200,
      category: null,
      lifecycle_status: "archived",
      processing_status: null,
      created_at: "2026-12-03T00:00:00Z",
    };
    const restored = { ...archived, lifecycle_status: "ready" };
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/audit")) return { ok: true, json: async () => [] } as Response;
      if (init?.method === "POST") return { ok: true, json: async () => restored } as Response;
      return { ok: true, json: async () => archived } as Response;
    });

    render(
      <MemoryRouter initialEntries={["/t/acme/documents/doc-archived"]}>
        <Routes>
          <Route path="/t/:orgSlug/documents/:documentId" element={<DocumentDetailPage />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(await screen.findByRole("button", { name: "Restore to library" }));

    expect(await screen.findByText("Document restored to the active library.")).toBeInTheDocument();
    expect(screen.getByText("ready")).toBeInTheDocument();
    expect(screen.getByText("quarantined")).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith(
      "/api/v1/documents/doc-archived/restore",
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        headers: { "X-CSRF-Token": "test-csrf" },
      }),
    );
  });
});
