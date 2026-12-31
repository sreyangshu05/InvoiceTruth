import { useEffect, useState } from "react";

import { NotificationItem } from "@/components/notifications/NotificationItem";
import { useNotifications } from "@/hooks/useNotifications";
import { useOrganization } from "@/contexts/useOrganization";

type Notification = {
  notification_id: string;
  category: string;
  priority: string;
  title: string;
  body: string;
  deep_link: string | null;
  created_at: string;
  status: string;
};

const priorityClasses: Record<string, string> = {
  critical: "bg-red-50 border-red-200 text-red-900",
  urgent: "bg-orange-50 border-orange-200 text-orange-900",
  important: "bg-amber-50 border-amber-200 text-amber-900",
  normal: "bg-blue-50 border-blue-200 text-blue-900",
  info: "bg-gray-50 border-gray-200 text-gray-900",
};

export function NotificationCenter() {
  const { activeOrganization } = useOrganization();
  const { listNotifications, markAsRead, markAllAsRead, dismiss } = useNotifications(
    activeOrganization?.id,
  );
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    void listNotifications({ organization_id: activeOrganization?.id, limit: 50, offset: 0 })
      .then((result) => {
        if (active) setNotifications(result);
      })
      .catch(() => {
        if (active) setError("Notifications could not be loaded.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [activeOrganization?.id, listNotifications]);

  async function handleMarkAsRead(id: string) {
    const succeeded = await markAsRead(id);
    if (succeeded) {
      setNotifications((current) =>
        current.map((notification) =>
          notification.notification_id === id ? { ...notification, status: "read" } : notification,
        ),
      );
    }
  }

  async function handleDismiss(id: string) {
    const succeeded = await dismiss(id);
    if (succeeded) {
      setNotifications((current) =>
        current.filter((notification) => notification.notification_id !== id),
      );
    }
  }

  async function handleMarkAllRead() {
    const succeeded = await markAllAsRead(activeOrganization?.id);
    if (succeeded) {
      setNotifications((current) =>
        current.map((notification) => ({ ...notification, status: "read" })),
      );
    }
  }

  return (
    <section
      className="mx-auto max-w-5xl space-y-5 p-6"
      aria-labelledby="notification-center-title"
    >
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 id="notification-center-title" className="text-2xl font-bold text-gray-900">
            Notifications
          </h1>
          <p className="mt-1 text-sm text-gray-600">Review updates for your workspace.</p>
        </div>
        <button
          type="button"
          onClick={() => void handleMarkAllRead()}
          className="rounded-lg border border-gray-300 px-3 py-2 text-sm font-medium hover:bg-gray-50"
        >
          Mark all read
        </button>
      </header>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-800">
          {error}
        </p>
      )}
      {loading ? (
        <p
          role="status"
          className="rounded-xl border border-gray-200 bg-white p-8 text-center text-sm text-gray-600"
        >
          Loading notifications…
        </p>
      ) : notifications.length === 0 ? (
        <p className="rounded-xl border border-gray-200 bg-white p-8 text-center text-sm text-gray-600">
          No notifications yet.
        </p>
      ) : (
        <ul className="divide-y divide-gray-100 rounded-xl border border-gray-200 bg-white">
          {notifications.map((notification) => (
            <NotificationItem
              key={notification.notification_id}
              notification={notification}
              onMarkAsRead={(id) => void handleMarkAsRead(id)}
              onDismiss={(id) => void handleDismiss(id)}
              priorityClass={priorityClasses[notification.priority] ?? priorityClasses.normal}
            />
          ))}
        </ul>
      )}
    </section>
  );
}
