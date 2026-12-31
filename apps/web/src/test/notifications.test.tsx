import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const notification = {
  notification_id: "notification-001",
  recipient_id: "recipient-001",
  event_type: "document.uploaded",
  category: "document",
  priority: "normal",
  title: "Document uploaded",
  body: "invoice.pdf is ready for review.",
  deep_link: null,
  deep_link_target: "workflow_task",
  deep_link_target_id: "task-001",
  status: "delivered",
  channel: "in_app",
  read_at: null,
  delivered_at: "2026-12-29T10:00:00Z",
  created_at: "2026-12-29T10:00:00Z",
  expires_at: null,
};

const mocks = vi.hoisted(() => ({
  fetchUnreadCount: vi.fn(),
  listNotifications: vi.fn(),
  markAsRead: vi.fn(),
  markAllAsRead: vi.fn(),
  dismiss: vi.fn(),
}));

vi.mock("@/hooks/useNotifications", () => ({
  useNotifications: () => ({
    unreadCount: 1,
    fetchUnreadCount: mocks.fetchUnreadCount,
    listNotifications: mocks.listNotifications,
    markAsRead: mocks.markAsRead,
    markAllAsRead: mocks.markAllAsRead,
    dismiss: mocks.dismiss,
  }),
}));

vi.mock("@/contexts/useOrganization", () => ({
  useOrganization: () => ({ activeOrganization: { id: "org-001", slug: "acme" } }),
}));

import { NotificationBell } from "@/components/notifications/NotificationBell";
import { NotificationCenter } from "@/components/notifications/NotificationCenter";

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

beforeEach(() => {
  mocks.listNotifications.mockResolvedValue([notification]);
  mocks.markAsRead.mockResolvedValue(true);
  mocks.markAllAsRead.mockResolvedValue(true);
  mocks.dismiss.mockResolvedValue(true);
});

describe("notification shell integration", () => {
  it("renders the API list response in the header bell and scopes it to the active workspace", async () => {
    render(
      <MemoryRouter initialEntries={["/t/acme/dashboard"]}>
        <Routes>
          <Route path="/t/:orgSlug/*" element={<NotificationBell organizationId="org-001" />} />
        </Routes>
      </MemoryRouter>,
    );

    fireEvent.click(screen.getByRole("button", { name: "Notifications, 1 unread" }));

    expect(await screen.findByText("Document uploaded")).toBeInTheDocument();
    expect(await screen.findByRole("link", { name: "View details" })).toHaveAttribute(
      "href",
      "/t/acme/workflows?tab=tasks&task=task-001",
    );
    expect(mocks.listNotifications).toHaveBeenCalledWith({
      organization_id: "org-001",
      limit: 10,
      offset: 0,
    });
  });

  it("loads, marks, and bulk marks workspace notifications in the center", async () => {
    render(
      <MemoryRouter initialEntries={["/t/acme/notifications"]}>
        <Routes>
          <Route path="/t/:orgSlug/*" element={<NotificationCenter />} />
        </Routes>
      </MemoryRouter>,
    );

    expect(await screen.findByText("Document uploaded")).toBeInTheDocument();
    expect(mocks.listNotifications).toHaveBeenCalledWith({
      organization_id: "org-001",
      limit: 50,
      offset: 0,
    });
    fireEvent.click(screen.getByRole("button", { name: "Mark all read" }));
    await waitFor(() => expect(mocks.markAllAsRead).toHaveBeenCalledWith("org-001"));
  });
});
