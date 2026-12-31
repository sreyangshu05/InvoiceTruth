import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router";

import { AuthProvider } from "@/contexts/AuthContext";
import { OrganizationContextProvider } from "@/contexts/OrganizationContext";
import { DashboardPage } from "@/pages/dashboard/DashboardPage";

const dashboardApi = vi.hoisted(() => ({ get: vi.fn(), put: vi.fn() }));

vi.mock("@/lib/api", () => ({ apiClient: dashboardApi }));

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

describe("dashboard document metric", () => {
  it("loads a real document count for an explicit period and active organization", async () => {
    dashboardApi.get.mockResolvedValue({
      data: {
        visible_sections: [
          "documentsReceived",
          "documentsAwaiting",
          "paymentObligations",
          "reconciliationKpi",
          "reconciliation",
          "financialTrend",
          "outstandingWork",
          "actionCenter",
          "recentActivity",
        ],
      },
    });
    dashboardApi.put.mockResolvedValue({ data: {} });
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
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
        return {
          ok: true,
          json: async () => ({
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
                  timezone: "UTC",
                  default_currency: "USD",
                  created_at: "2026-01-01T00:00:00Z",
                  updated_at: "2026-01-01T00:00:00Z",
                },
              },
            ],
          }),
        };
      }
      if (url === "/api/v1/organizations/slug/acme-contracting") {
        return {
          ok: true,
          json: async () => ({
            id: "org-001",
            name: "Acme Contracting",
            slug: "acme-contracting",
            status: "active",
            country: "US",
            timezone: "UTC",
            default_currency: "USD",
          }),
        };
      }
      if (url.startsWith("/api/v1/organizations/org-001/dashboard/summary?")) {
        return {
          ok: true,
          json: async () => ({
            status: "available",
            metrics: {
              open_obligations: 0,
              outstanding_amount_by_currency: {},
              unmatched_bank_transactions: 0,
              reconciliation_exceptions: 0,
              assigned_tasks: 0,
              overdue_tasks: 0,
              payment_amount_by_currency: {},
            },
          }),
        };
      }
      if (url.startsWith("/api/v1/workflowflow/tasks/my-tasks?")) {
        return { ok: true, json: async () => [] };
      }
      if (url.startsWith("/api/v1/notifications?")) {
        return { ok: true, json: async () => [] };
      }
      if (url === "/api/v1/organizations/org-001/dashboard/metrics/documents-awaiting-processing") {
        return {
          ok: true,
          json: async () => ({ count: 2, as_of: "2026-12-05T12:00:00Z" }),
        };
      }
      if (
        url ===
        "/api/v1/organizations/org-001/dashboard/metrics/documents-received?period_start=2026-12-01&period_end=2026-12-05"
      ) {
        return {
          ok: true,
          json: async () => ({ count: 3, as_of: "2026-12-05T12:00:00Z" }),
        };
      }
      if (
        url ===
        "/api/v1/organizations/org-001/dashboard/activity?period_start=2026-12-01&period_end=2026-12-05"
      ) {
        return {
          ok: true,
          json: async () => ({
            items: [
              {
                id: "activity-001",
                event_type: "document.uploaded",
                actor_label: "You",
                document_id: "document-001",
                target_type: "document",
                target_id: "document-001",
                occurred_at: "2026-12-05T10:00:00Z",
              },
              {
                id: "activity-002",
                event_type: "membership.role.changed",
                actor_label: "A team member",
                target_type: "team",
                target_id: null,
                occurred_at: "2026-12-05T09:00:00Z",
              },
              {
                id: "activity-003",
                event_type: "workflow.task_completed",
                actor_label: "You",
                target_type: "workflow",
                target_id: null,
                occurred_at: "2026-12-05T08:00:00Z",
              },
            ],
          }),
        };
      }
      return { ok: false, status: 404 };
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <MemoryRouter initialEntries={["/t/acme-contracting/dashboard"]}>
        <AuthProvider>
          <OrganizationContextProvider>
            <Routes>
              <Route path="/t/:orgSlug/dashboard" element={<DashboardPage />} />
            </Routes>
          </OrganizationContextProvider>
        </AuthProvider>
      </MemoryRouter>,
    );

    expect(await screen.findByRole("heading", { name: "Overview" })).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText("Period start (UTC)"), {
      target: { value: "2026-12-01" },
    });
    fireEvent.change(screen.getByLabelText("Period end (UTC)"), {
      target: { value: "2026-12-05" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Apply period" }));

    await waitFor(() => expect(screen.getByText("3")).toBeInTheDocument());
    expect(await screen.findAllByText(/Updated .* UTC/)).toHaveLength(2);
    expect(screen.getByText("2")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "Open document" })).toHaveAttribute(
      "href",
      "/t/acme-contracting/documents/document-001",
    );
    expect(await screen.findByRole("link", { name: "Open team" })).toHaveAttribute(
      "href",
      "/t/acme-contracting/team-members",
    );
    expect(await screen.findByRole("link", { name: "Open workflow" })).toHaveAttribute(
      "href",
      "/t/acme-contracting/workflows?tab=executions",
    );
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining("/api/v1/organizations/org-001/dashboard/summary?period_start="),
      expect.objectContaining({ credentials: "include" }),
    );

    fireEvent.click(screen.getByRole("button", { name: "Customize dashboard" }));
    fireEvent.click(screen.getByRole("checkbox", { name: "Documents received" }));
    await waitFor(() => {
      expect(window.localStorage.getItem("invoicetruth.dashboard.user-001.org-001")).toContain(
        '"documentsReceived":false',
      );
    });
    expect(screen.queryByText("Documents Received")).not.toBeInTheDocument();
    await waitFor(() =>
      expect(dashboardApi.put).toHaveBeenCalledWith(
        "/organizations/org-001/dashboard/preferences",
        expect.objectContaining({
          visible_sections: expect.not.arrayContaining(["documentsReceived"]),
        }),
      ),
    );
  });
});
