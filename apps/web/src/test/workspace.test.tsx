import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, it, vi } from "vitest";

import { router } from "@/app/router";
import { GlobalSearch } from "@/components/dashboard/GlobalSearch";
import { SidebarNavigation } from "@/components/navigation/SidebarNavigation";
import { NAVIGATION_GROUPS } from "@/components/navigation/navigationConfig";
import { Breadcrumb, resolvePageBreadcrumb } from "@/components/layout";

type RouteLike = { path?: string; children?: RouteLike[] };

function collectRoutePaths(routes: RouteLike[], parentPath = ""): string[] {
  return routes.flatMap((route) => {
    const path = route.path
      ? [parentPath, route.path].filter(Boolean).join("/").replace(/\/+/g, "/")
      : parentPath;
    return [
      ...(route.path ? [path] : []),
      ...(route.children ? collectRoutePaths(route.children, path) : []),
    ];
  });
}

describe("server-resolved workspace navigation", () => {
  afterEach(cleanup);
  it("shows only implemented destinations the current grant set permits", () => {
    render(
      <MemoryRouter initialEntries={["/t/acme/dashboard"]}>
        <SidebarNavigation
          orgSlug="acme"
          capabilities={new Set(["document.read", "membership.manage"])}
        />
      </MemoryRouter>,
    );

    expect(screen.getByRole("link", { name: "Overview" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByRole("link", { name: "Documents" })).toHaveAttribute(
      "href",
      "/t/acme/documents",
    );
    expect(screen.getByRole("link", { name: "Team & Members" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Payments" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Organization Settings" })).not.toBeInTheDocument();
  });

  it("does not infer grants from a role label", () => {
    render(
      <MemoryRouter>
        <SidebarNavigation orgSlug="acme" capabilities={new Set()} />
      </MemoryRouter>,
    );

    expect(screen.getByRole("link", { name: "Overview" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Documents" })).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Team & Members" })).not.toBeInTheDocument();
  });

  it("maps every shipped sidebar destination to a real workspace route", () => {
    const routePaths = collectRoutePaths(router.routes as RouteLike[]);
    const destinations = NAVIGATION_GROUPS.flatMap((group) => group.items).map((item) =>
      item.href.replace("{orgSlug}", ":orgSlug"),
    );
    expect(destinations.length).toBeGreaterThan(0);
    for (const destination of destinations) expect(routePaths).toContain(destination);
  });

  it("resolves a breadcrumb trail for every registered tenant route", () => {
    const tenantRoutes = collectRoutePaths(router.routes as RouteLike[]).filter(
      (path) => path.replace(/^\/+/, "").startsWith("t/:orgSlug/") && !path.includes("*"),
    );
    const recordId = "12345678-1234-1234-1234-123456789012";
    expect(tenantRoutes.length).toBeGreaterThan(20);
    for (const route of tenantRoutes) {
      const pathname = `/${route.replace(/^\/+/, "")}`
        .replace(":orgSlug", "acme")
        .replace(/:[A-Za-z]+/g, recordId);
      const items = resolvePageBreadcrumb(pathname);
      expect(items.length, pathname).toBeGreaterThanOrEqual(2);
      expect(items.at(-1)?.label, pathname).toBeTruthy();
    }
  });
});

describe("page breadcrumbs", () => {
  it("exposes linked parents and marks the current page", () => {
    render(
      <MemoryRouter>
        <Breadcrumb
          items={[
            { label: "Acme", to: "/t/acme/dashboard" },
            { label: "Documents", to: "/t/acme/documents" },
            { label: "Invoice.pdf" },
          ]}
        />
      </MemoryRouter>,
    );
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toBeInTheDocument();
    expect(screen.getByRole("list")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Documents" })).toHaveAttribute(
      "href",
      "/t/acme/documents",
    );
    expect(screen.getByText("Invoice.pdf")).toHaveAttribute("aria-current", "page");
  });
});

describe("workspace search", () => {
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("searches active-tenant records and links results to their workspace pages", async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        items: [
          {
            id: "document-123",
            kind: "document",
            title: "invoice-acme.pdf",
            description: "supplier_invoice · uploaded",
          },
          {
            id: "invoice-123",
            kind: "invoice",
            title: "INV-123",
            description: "Acme Supply · extracted",
          },
          {
            id: "obligation-123",
            kind: "obligation",
            title: "OBL-123",
            description: "Acme Supply · open",
          },
          {
            id: "task-123",
            kind: "task",
            title: "Review invoice",
            description: "high · open",
          },
        ],
      }),
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter>
        <GlobalSearch orgSlug="acme" />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByRole("searchbox", { name: /Search workspace records in acme/ }), {
      target: { value: "invoice" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByRole("link", { name: /invoice-acme\.pdf/ })).toHaveAttribute(
      "href",
      "/t/acme/documents/document-123",
    );
    expect(screen.getByRole("link", { name: /INV-123/ })).toHaveAttribute(
      "href",
      "/t/acme/procurement?invoice=invoice-123",
    );
    expect(screen.getByRole("link", { name: /OBL-123/ })).toHaveAttribute(
      "href",
      "/t/acme/payments/obligations/obligation-123",
    );
    expect(screen.getByRole("link", { name: /Review invoice/ })).toHaveAttribute(
      "href",
      "/t/acme/workflows?tab=tasks&task=task-123",
    );
    expect(fetchMock).toHaveBeenCalledWith("/api/v1/search?query=invoice&limit=5", {
      credentials: "include",
    });
  });

  it("reports a search service error accessibly", async () => {
    const fetchMock = vi.fn().mockResolvedValue({ ok: false, status: 503 });
    vi.stubGlobal("fetch", fetchMock);
    render(
      <MemoryRouter>
        <GlobalSearch orgSlug="acme" />
      </MemoryRouter>,
    );
    fireEvent.change(screen.getByRole("searchbox", { name: /Search workspace records in acme/ }), {
      target: { value: "invoice" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Search" }));
    await waitFor(() =>
      expect(
        screen.getAllByText("Workspace search is unavailable. Try again.")[0],
      ).toBeInTheDocument(),
    );
  });
});
