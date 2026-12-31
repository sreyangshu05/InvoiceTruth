// InvoiceTruth Shell Integration Tests
//
// P05-023 — Complete Application Shell & Dashboard Integration Testing
//
// STATUS: Implemented against the existing frontend foundation.
//
// Tests verify that components work with real backend API patterns and
// proper empty/unavailable states. No mock data is used.
//

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { cleanup, render, fireEvent, waitFor, screen, within } from "@testing-library/react";
import { BrowserRouter, MemoryRouter, Route, Routes } from "react-router";

const mockFetch = vi.fn();
global.fetch = mockFetch;

const mockMemberships = {
  items: [
    {
      id: "membership-001",
      user_id: "user-001",
      organization_id: "org-001",
      role: "owner",
      status: "active",
      invitation_source: null,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
      organization: {
        id: "org-001",
        name: "Acme Contracting",
        slug: "acme-contracting",
        status: "active",
        country: "US",
        timezone: "America/New_York",
        default_currency: "USD",
        created_at: "2026-01-01T00:00:00Z",
        updated_at: "2026-01-01T00:00:00Z",
      },
    },
  ],
};

beforeEach(() => {
  mockFetch.mockReset();
});

afterEach(cleanup);

describe("Authentication Context", () => {
  it("fetchSession returns authenticated status", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => ({ authenticated: true }),
    });
    const { fetchSession } = await import("@/auth");
    const result = await fetchSession();
    expect(result.authenticated).toBe(true);
  });

  it("fetchSession returns unauthenticated on 401", async () => {
    mockFetch.mockResolvedValueOnce({ ok: false, status: 401 });
    const { fetchSession } = await import("@/auth");
    const result = await fetchSession();
    expect(result.authenticated).toBe(false);
  });

  it("does not authenticate when the session has no resolvable user", async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ authenticated: true }) })
      .mockResolvedValueOnce({ ok: false, status: 401 });
    const { AuthProvider } = await import("@/contexts/AuthContext");
    const { useAuth } = await import("@/contexts/useAuth");
    function AuthStatus() {
      const auth = useAuth();
      return (
        <p>{auth.loading ? "loading" : auth.authenticated ? "authenticated" : "signed out"}</p>
      );
    }

    render(
      <AuthProvider>
        <AuthStatus />
      </AuthProvider>,
    );

    expect(await screen.findByText("signed out")).toBeInTheDocument();
  });
});

describe("Organization Context", () => {
  it("does not request tenant memberships without an authenticated session", async () => {
    const { AuthProvider } = await import("@/contexts/AuthContext");
    const { OrganizationContextProvider } = await import("@/contexts/OrganizationContext");
    render(
      <AuthProvider>
        <OrganizationContextProvider>
          <p>application</p>
        </OrganizationContextProvider>
      </AuthProvider>,
    );

    await waitFor(() => expect(mockFetch).toHaveBeenCalledTimes(1));
    expect(mockFetch).toHaveBeenCalledWith(
      "/api/v1/auth/session",
      expect.objectContaining({ credentials: "include" }),
    );
  });
});

describe("Protected workspace route", () => {
  it("redirects to sign in when the backend has no authenticated session", async () => {
    mockFetch.mockResolvedValueOnce({ ok: false, status: 401 });
    const { AppShell } = await import("@/components/shell/AppShell");
    const { AuthProvider } = await import("@/contexts/AuthContext");
    const { OrganizationContextProvider } = await import("@/contexts/OrganizationContext");
    const { LoginPage } = await import("@/routes/LoginPage");

    render(
      <MemoryRouter initialEntries={["/t/acme/dashboard"]}>
        <AuthProvider>
          <OrganizationContextProvider>
            <Routes>
              <Route path="/login" element={<LoginPage />} />
              <Route path="/t/:orgSlug/*" element={<AppShell />} />
            </Routes>
          </OrganizationContextProvider>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(
      await screen.findByRole("heading", { name: "Continue to your workspace" }),
    ).toBeInTheDocument();
    expect(mockFetch).toHaveBeenCalledTimes(1);
  });

  it("loads navigation grants from the active organization API", async () => {
    document.cookie = "invoicetruth_session_csrf=test-csrf; path=/";
    mockFetch.mockImplementation(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/v1/auth/session") {
        return {
          ok: true,
          json: async () => ({ authenticated: true, organization_id: "org-001" }),
        };
      }
      if (url === "/api/v1/users/me") {
        return {
          ok: true,
          json: async () => ({
            id: "user-001",
            email: "user@example.com",
            account_status: "active",
            verification_state: "verified",
            created_at: "2026-01-01T00:00:00Z",
            updated_at: "2026-01-01T00:00:00Z",
            last_login_at: null,
          }),
        };
      }
      if (url === "/api/v1/organizations/users/me/memberships") {
        return { ok: true, json: async () => mockMemberships };
      }
      if (url === "/api/v1/organizations/org-001/capabilities") {
        return { ok: true, json: async () => ({ items: ["organization.read", "document.read"] }) };
      }
      return { ok: false, status: 404 };
    });
    const { AppShell } = await import("@/components/shell/AppShell");
    const { AuthProvider } = await import("@/contexts/AuthContext");
    const { OrganizationContextProvider } = await import("@/contexts/OrganizationContext");

    render(
      <MemoryRouter initialEntries={["/t/acme-contracting/dashboard"]}>
        <AuthProvider>
          <OrganizationContextProvider>
            <Routes>
              <Route path="/t/:orgSlug/*" element={<AppShell />}>
                <Route path="*" element={<p>Workspace content</p>} />
              </Route>
            </Routes>
          </OrganizationContextProvider>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Workspace content")).toBeInTheDocument();
    await waitFor(() =>
      expect(mockFetch).toHaveBeenCalledWith(
        "/api/v1/organizations/org-001/capabilities",
        expect.objectContaining({ credentials: "include" }),
      ),
    );
    expect(screen.getAllByRole("link", { name: "Documents" }).length).toBeGreaterThan(0);
    expect(screen.queryByRole("link", { name: "Team & Members" })).not.toBeInTheDocument();

    const trigger = screen.getByRole("button", { name: "Open navigation" });
    fireEvent.click(trigger);
    const dialog = await screen.findByRole("dialog", {
      name: "Acme Contracting navigation",
    });
    const closeButton = within(dialog).getByRole("button", { name: "Close" });
    await waitFor(() => expect(closeButton).toHaveFocus());
    fireEvent.keyDown(dialog, { key: "Escape" });
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    await waitFor(() => expect(trigger).toHaveFocus());

    fireEvent.click(trigger);
    const reopenedDialog = await screen.findByRole("dialog", {
      name: "Acme Contracting navigation",
    });
    const focusable = reopenedDialog.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
    );
    const first = focusable[0];
    const last = focusable[focusable.length - 1];
    expect(first).toHaveAccessibleName("InvoiceTruth");
    last.focus();
    fireEvent.keyDown(last, { key: "Tab" });
    expect(first).toHaveFocus();
  });
});

describe("Organization Switcher", () => {
  it("shows active organization when single membership", async () => {
    mockFetch
      .mockResolvedValueOnce({ ok: true, json: async () => ({ authenticated: true }) })
      .mockResolvedValueOnce({
        ok: true,
        json: async () => ({
          id: "user-001",
          email: "user@example.com",
          account_status: "active",
          verification_state: "verified",
          created_at: "2026-01-01T00:00:00Z",
          updated_at: "2026-01-01T00:00:00Z",
          last_login_at: null,
        }),
      });
    mockFetch.mockResolvedValueOnce({
      ok: true,
      json: async () => mockMemberships,
    });
    const { OrganizationSwitcher } = await import("@/components/organization/OrganizationSwitcher");
    const { OrganizationContextProvider } = await import("@/contexts/OrganizationContext");
    const { AuthProvider } = await import("@/contexts/AuthContext");

    const { getByText } = render(
      <BrowserRouter>
        <AuthProvider>
          <OrganizationContextProvider>
            <OrganizationSwitcher />
          </OrganizationContextProvider>
        </AuthProvider>
      </BrowserRouter>,
    );

    await waitFor(() => expect(getByText("Acme Contracting")).toBeInTheDocument());
  });
});

describe("KPI Card", () => {
  it("renders metric label and value", async () => {
    const { KPICard } = await import("@/components/dashboard/KPICard");
    const { getByText } = render(
      <KPICard label="Documents Received" value="142" status="normal" />,
    );
    expect(getByText("Documents Received")).toBeInTheDocument();
    expect(getByText("142")).toBeInTheDocument();
  });

  it("renders currency combined with value", async () => {
    const { KPICard } = await import("@/components/dashboard/KPICard");
    const { getByText } = render(
      <KPICard label="Outstanding Payables" value="84500.00" currency="USD" status="normal" />,
    );
    expect(getByText("Outstanding Payables")).toBeInTheDocument();
    expect(getByText(/84500\.00/)).toBeInTheDocument();
  });

  it("renders lowercase warning status", async () => {
    const { KPICard } = await import("@/components/dashboard/KPICard");
    const { getByText } = render(<KPICard label="Test" value="1" status="warning" />);
    expect(getByText("warning")).toBeInTheDocument();
  });
});

describe("Empty State", () => {
  it("renders title and description", async () => {
    const { EmptyState } = await import("@/components/feedback");
    const { getByText } = render(
      <EmptyState title="No records found" description="There are no documents to display." />,
    );
    expect(getByText("No records found")).toBeInTheDocument();
    expect(getByText("There are no documents to display.")).toBeInTheDocument();
  });
});

describe("Error State", () => {
  it("renders title and retry button", async () => {
    const { ErrorState } = await import("@/components/feedback");
    const handleRetry = vi.fn();
    const { getByText, getByRole } = render(
      <ErrorState
        title="Something went wrong"
        description="Please try again."
        onRetry={handleRetry}
      />,
    );
    expect(getByText("Something went wrong")).toBeInTheDocument();
    const retryButton = getByRole("button", { name: /try again/i });
    expect(retryButton).toBeInTheDocument();
    fireEvent.click(retryButton);
    expect(handleRetry).toHaveBeenCalledTimes(1);
  });
});

describe("Data Table", () => {
  it("renders columns and rows", async () => {
    const { DataTable } = await import("@/components/table/DataTable");
    const { getByText } = render(
      <DataTable
        columns={[
          { key: "name", label: "Name", align: "left" },
          { key: "amount", label: "Amount", align: "right" },
        ]}
        rows={[
          { id: "row-1", values: { name: "Invoice A", amount: "100.00" } },
          { id: "row-2", values: { name: "Invoice B", amount: "200.00" } },
        ]}
      />,
    );
    expect(getByText("Name")).toBeInTheDocument();
    expect(getByText("Amount")).toBeInTheDocument();
    expect(getByText("Invoice A")).toBeInTheDocument();
    expect(getByText("100.00")).toBeInTheDocument();
    expect(getByText("Invoice B")).toBeInTheDocument();
    expect(getByText("200.00")).toBeInTheDocument();
  });

  it("shows empty message when no rows", async () => {
    const { DataTable } = await import("@/components/table/DataTable");
    const { getByText } = render(
      <DataTable
        columns={[{ key: "name", label: "Name" }]}
        rows={[]}
        emptyMessage="No invoices found."
      />,
    );
    expect(getByText("No invoices found.")).toBeInTheDocument();
  });
});

describe("Pagination", () => {
  it("renders page info and navigation", async () => {
    const { Pagination } = await import("@/components/table/Pagination");
    const handlePageChange = vi.fn();
    const { getByText, container } = render(
      <Pagination page={1} pageSize={10} total={25} onPageChange={handlePageChange} />,
    );
    expect(getByText("Page 1 of 3")).toBeInTheDocument();
    const nextButton = container.querySelector("button:last-of-type");
    expect(nextButton).not.toBeNull();
    fireEvent.click(nextButton as HTMLButtonElement);
    expect(handlePageChange).toHaveBeenCalledWith(2);
  });

  it("disables next button on last page", async () => {
    const { Pagination } = await import("@/components/table/Pagination");
    const { container } = render(
      <Pagination page={3} pageSize={10} total={25} onPageChange={vi.fn()} />,
    );
    const nextButton = container.querySelector("button:last-of-type");
    expect(nextButton).not.toBeNull();
    expect(nextButton).toHaveAttribute("disabled");
  });
});

describe("Status Badge", () => {
  it("renders lowercase status text", async () => {
    const { StatusBadge } = await import("@/components/table/FinancialCell");
    const { getByText } = render(<StatusBadge status="blocking" />);
    expect(getByText("blocking")).toBeInTheDocument();
  });
});
