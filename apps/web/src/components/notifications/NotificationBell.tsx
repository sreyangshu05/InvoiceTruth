import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router";
import { Bell } from "lucide-react";

import { NotificationItem } from "@/components/notifications/NotificationItem";
import { useNotifications } from "@/hooks/useNotifications";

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

export function NotificationBell({
  className = "",
  organizationId,
}: {
  className?: string;
  organizationId: string;
}) {
  const navigate = useNavigate();
  const { orgSlug } = useParams();
  const { unreadCount, fetchUnreadCount, listNotifications, markAsRead, dismiss } =
    useNotifications(organizationId);
  const [isOpen, setIsOpen] = useState(false);
  const [snapshot, setSnapshot] = useState<{
    organizationId: string;
    notifications: Notification[];
    error: string | null;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const currentSnapshot = snapshot?.organizationId === organizationId ? snapshot : null;
  const loaded = currentSnapshot !== null && currentSnapshot.error === null;
  const notifications = currentSnapshot?.notifications ?? [];
  const error = currentSnapshot?.error ?? null;
  const rootRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    void fetchUnreadCount(organizationId);
  }, [fetchUnreadCount, organizationId]);

  useEffect(() => {
    if (!isOpen) return;
    const closeOnOutsidePointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setIsOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setIsOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen || loaded) return;
    let active = true;
    void listNotifications({ organization_id: organizationId, limit: 10, offset: 0 })
      .then((result) => {
        if (active) {
          setSnapshot({ organizationId, notifications: result, error: null });
        }
      })
      .catch(() => {
        if (active)
          setSnapshot({
            organizationId,
            notifications: [],
            error: "Notifications could not be loaded.",
          });
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [isOpen, loaded, listNotifications, organizationId]);

  async function handleMarkAsRead(id: string) {
    if (await markAsRead(id)) {
      setSnapshot((current) =>
        current?.organizationId !== organizationId
          ? current
          : {
              ...current,
              notifications: current.notifications.map((item) =>
                item.notification_id === id ? { ...item, status: "read" } : item,
              ),
            },
      );
      await fetchUnreadCount(organizationId);
    }
  }

  async function handleDismiss(id: string) {
    if (await dismiss(id)) {
      setSnapshot((current) =>
        current?.organizationId !== organizationId
          ? current
          : {
              ...current,
              notifications: current.notifications.filter((item) => item.notification_id !== id),
            },
      );
      await fetchUnreadCount(organizationId);
    }
  }

  function toggleOpen() {
    if (!isOpen && !loaded) setLoading(true);
    setIsOpen((open) => !open);
  }

  return (
    <div ref={rootRef} className={`relative ${className}`}>
      <button
        type="button"
        ref={triggerRef}
        onClick={toggleOpen}
        className="relative rounded-lg p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-800 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
        aria-label={`Notifications${unreadCount ? `, ${unreadCount} unread` : ""}`}
        aria-expanded={isOpen}
        aria-controls="notification-popover"
      >
        <Bell className="h-5 w-5" />
        {unreadCount > 0 && (
          <span className="absolute -right-1 -top-1 grid h-5 min-w-5 place-items-center rounded-full bg-red-600 px-1 text-xs font-semibold text-white">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>
      {isOpen && (
        <section
          id="notification-popover"
          className="absolute right-0 z-50 mt-2 w-[min(24rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-gray-200 bg-white shadow-lg"
          aria-label="Recent notifications"
          aria-live="polite"
        >
          <header className="flex items-center justify-between border-b border-gray-100 p-4">
            <h2 className="font-semibold text-gray-900">Notifications</h2>
            <button
              type="button"
              onClick={() => {
                setIsOpen(false);
                if (orgSlug) navigate(`/t/${encodeURIComponent(orgSlug)}/notifications`);
              }}
              className="rounded-sm text-sm font-medium text-blue-700 underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
            >
              View all
            </button>
          </header>
          {loading ? (
            <p role="status" className="p-6 text-center text-sm text-gray-600">
              Loading…
            </p>
          ) : error ? (
            <p role="alert" className="p-6 text-center text-sm text-red-700">
              {error}
            </p>
          ) : notifications.length === 0 ? (
            <p className="p-6 text-center text-sm text-gray-600">No notifications yet.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-gray-100 overflow-y-auto">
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
      )}
    </div>
  );
}
