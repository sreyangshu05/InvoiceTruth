import { useState, useEffect, useCallback } from "react";
import { useAuth } from "../contexts/useAuth";
import { readCsrfToken } from "../auth";

interface Notification {
  notification_id: string;
  recipient_id: string;
  event_type: string;
  category: string;
  priority: string;
  title: string;
  body: string;
  deep_link: string | null;
  deep_link_target: string | null;
  deep_link_target_id: string | null;
  status: string;
  channel: string;
  read_at: string | null;
  delivered_at: string | null;
  created_at: string;
  expires_at: string | null;
}

interface UnreadCountResponse {
  unread_count: number;
}

interface ListNotificationsParams {
  organization_id?: string;
  status?: string;
  category?: string;
  priority?: string;
  limit?: number;
  offset?: number;
}

interface NotificationEventMessage {
  type?: string;
  data?: Notification;
}

interface UnreadCountEventMessage {
  type?: string;
  count?: number;
}

const API_BASE = "/api/v1/notifications";

function mutationHeaders(): HeadersInit {
  const csrf = readCsrfToken();
  return csrf ? { "X-CSRF-Token": csrf } : {};
}

// Event source for SSE connection
let eventSource: EventSource | null = null;
let realtimeCallbacks: {
  onNotification?: (notification: Notification) => void;
  onUnreadCount?: (count: number) => void;
} = {};

export function useNotifications(organizationId?: string) {
  const { user } = useAuth();
  const [unreadCount, setUnreadCount] = useState(0);

  // Fetch unread count
  const fetchUnreadCount = useCallback(
    async (targetOrganizationId = organizationId) => {
      if (!user) return;

      try {
        const query = targetOrganizationId
          ? `?organization_id=${encodeURIComponent(targetOrganizationId)}`
          : "";
        const response = await fetch(`${API_BASE}/unread-count${query}`, {
          credentials: "include",
        });

        if (response.ok) {
          const data: UnreadCountResponse = await response.json();
          setUnreadCount(data.unread_count);
        }
      } catch (error) {
        console.error("Failed to fetch unread count:", error);
      }
    },
    [organizationId, user],
  );

  // List notifications
  const listNotifications = useCallback(
    async (params: ListNotificationsParams = {}) => {
      if (!user) return [];

      const searchParams = new URLSearchParams();
      if (params.organization_id) searchParams.set("organization_id", params.organization_id);
      if (params.status) searchParams.set("status", params.status);
      if (params.category) searchParams.set("category", params.category);
      if (params.priority) searchParams.set("priority", params.priority);
      if (params.limit) searchParams.set("limit", params.limit.toString());
      if (params.offset) searchParams.set("offset", params.offset.toString());

      try {
        const response = await fetch(`${API_BASE}?${searchParams.toString()}`, {
          credentials: "include",
        });

        if (response.ok) {
          return (await response.json()) as Notification[];
        }
        throw new Error("Notifications could not be loaded.");
      } catch (error) {
        console.error("Failed to list notifications:", error);
        throw error;
      }
    },
    [user],
  );

  // Get single notification
  const getNotification = useCallback(
    async (notificationId: string) => {
      if (!user) return null;

      try {
        const response = await fetch(`${API_BASE}/${notificationId}`, {
          headers: {},
        });

        if (response.ok) {
          return (await response.json()) as Notification;
        }
      } catch (error) {
        console.error("Failed to get notification:", error);
      }

      return null;
    },
    [user],
  );

  // Mark as read
  const markAsRead = useCallback(
    async (notificationId: string) => {
      if (!user) return;

      try {
        const response = await fetch(`${API_BASE}/${notificationId}/read`, {
          method: "POST",
          credentials: "include",
          headers: mutationHeaders(),
        });

        return response.ok;
      } catch (error) {
        console.error("Failed to mark as read:", error);
        return false;
      }
    },
    [user],
  );

  // Mark as unread
  const markAsUnread = useCallback(
    async (notificationId: string) => {
      if (!user) return;

      try {
        const response = await fetch(`${API_BASE}/${notificationId}/unread`, {
          method: "POST",
          credentials: "include",
          headers: mutationHeaders(),
        });

        return response.ok;
      } catch (error) {
        console.error("Failed to mark as unread:", error);
        return false;
      }
    },
    [user],
  );

  // Mark all as read
  const markAllAsRead = useCallback(
    async (targetOrganizationId = organizationId) => {
      if (!user) return;

      try {
        const query = targetOrganizationId
          ? `?organization_id=${encodeURIComponent(targetOrganizationId)}`
          : "";
        const response = await fetch(`${API_BASE}/read-all${query}`, {
          method: "POST",
          credentials: "include",
          headers: mutationHeaders(),
        });

        return response.ok;
      } catch (error) {
        console.error("Failed to mark all as read:", error);
        return false;
      }
    },
    [organizationId, user],
  );

  // Dismiss notification
  const dismiss = useCallback(
    async (notificationId: string) => {
      if (!user) return;

      try {
        const response = await fetch(`${API_BASE}/${notificationId}/dismiss`, {
          method: "POST",
          credentials: "include",
          headers: mutationHeaders(),
        });

        return response.ok;
      } catch (error) {
        console.error("Failed to dismiss:", error);
        return false;
      }
    },
    [user],
  );

  // Get grouped notifications
  const getGroupedNotifications = useCallback(
    async (
      params: {
        organization_id?: string;
        group_window_minutes?: number;
        limit?: number;
        offset?: number;
      } = {},
    ) => {
      if (!user) return [];

      const searchParams = new URLSearchParams();
      if (params.organization_id) searchParams.set("organization_id", params.organization_id);
      if (params.group_window_minutes)
        searchParams.set("group_window_minutes", params.group_window_minutes.toString());
      if (params.limit) searchParams.set("limit", params.limit.toString());
      if (params.offset) searchParams.set("offset", params.offset.toString());

      try {
        const response = await fetch(`${API_BASE}/grouped?${searchParams.toString()}`, {
          headers: {},
        });

        if (response.ok) {
          return await response.json();
        }
      } catch (error) {
        console.error("Failed to get grouped notifications:", error);
      }

      return [];
    },
    [user],
  );

  // Handle deep link
  const handleDeepLink = useCallback(
    async (_notificationId: string, token: string) => {
      if (!user) return null;

      try {
        const response = await fetch(`${API_BASE}/deep-link`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ token }),
        });

        if (response.ok) {
          return await response.json();
        }
      } catch (error) {
        console.error("Failed to handle deep link:", error);
      }

      return null;
    },
    [user],
  );

  // Real-time connection
  const connectRealtime = useCallback(
    (
      onNotification?: (notification: Notification) => void,
      onUnreadCount?: (count: number) => void,
    ) => {
      if (!user) return () => {};

      // Store callbacks
      realtimeCallbacks.onNotification = onNotification;
      realtimeCallbacks.onUnreadCount = onUnreadCount;

      // Close existing connection
      if (eventSource) {
        eventSource.close();
      }

      // Create new SSE connection
      const url = `${API_BASE}/stream`;
      eventSource = new EventSource(url, {
        withCredentials: true,
      });

      eventSource.onopen = () => {
        console.log("SSE connection opened");
      };

      eventSource.addEventListener("notification", (event) => {
        try {
          const data = JSON.parse(event.data) as NotificationEventMessage;
          if (data.type === "notification" && data.data && onNotification) {
            onNotification(data.data);
          }
        } catch (error) {
          console.error("Failed to parse notification event:", error);
        }
      });

      eventSource.addEventListener("unread_count", (event) => {
        try {
          const data = JSON.parse(event.data) as UnreadCountEventMessage;
          if (data.type === "unread_count" && typeof data.count === "number" && onUnreadCount) {
            onUnreadCount(data.count);
          }
        } catch (error) {
          console.error("Failed to parse unread count event:", error);
        }
      });

      eventSource.addEventListener("connected", (event) => {
        console.log("SSE connected:", event.data);
      });

      eventSource.addEventListener("ping", () => {
        // Heartbeat received
      });

      eventSource.onerror = (error) => {
        console.error("SSE error:", error);
        // EventSource automatically reconnects
      };

      // Return cleanup function
      return () => {
        if (eventSource) {
          eventSource.close();
          eventSource = null;
        }
      };
    },
    [user],
  );

  const disconnectRealtime = useCallback(() => {
    if (eventSource) {
      eventSource.close();
      eventSource = null;
    }
    realtimeCallbacks = {};
  }, []);

  // Fetch unread count on mount and when user changes
  useEffect(() => {
    if (user) {
      const initialFetch = window.setTimeout(() => {
        void fetchUnreadCount(organizationId);
      }, 0);

      // Poll for unread count as fallback (every 60 seconds)
      const interval = setInterval(() => void fetchUnreadCount(organizationId), 60000);
      return () => {
        window.clearTimeout(initialFetch);
        clearInterval(interval);
      };
    }
  }, [user, fetchUnreadCount, organizationId]);

  return {
    unreadCount,
    fetchUnreadCount,
    listNotifications,
    getNotification,
    markAsRead,
    markAsUnread,
    markAllAsRead,
    dismiss,
    getGroupedNotifications,
    handleDeepLink,
    connectRealtime,
    disconnectRealtime,
  };
}
