import { useEffect, useState } from "react";
import { Link } from "react-router";

type Task = {
  id: string;
  title: string;
  priority: string;
  due_at: string | null;
  status: string;
};

type Notification = {
  notification_id: string;
  title: string;
  body: string;
  created_at: string;
};

export function ActionCenter({
  organizationId,
  orgSlug,
  documentsHref,
}: {
  organizationId: string;
  orgSlug: string;
  documentsHref?: string;
}) {
  const [tasks, setTasks] = useState<Task[]>([]);
  const [notifications, setNotifications] = useState<Notification[]>([]);
  const [taskState, setTaskState] = useState<"loading" | "ready" | "unavailable">("loading");
  const [notificationState, setNotificationState] = useState<"loading" | "ready" | "unavailable">(
    "loading",
  );

  useEffect(() => {
    const controller = new AbortController();
    fetch("/api/v1/workflowflow/tasks/my-tasks?limit=5", {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Tasks could not be loaded.");
        return (await response.json()) as Task[];
      })
      .then((items) => {
        setTasks(items);
        setTaskState("ready");
      })
      .catch(() => {
        if (!controller.signal.aborted) setTaskState("unavailable");
      });
    fetch(`/api/v1/notifications?organization_id=${organizationId}&limit=5&offset=0`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Notifications could not be loaded.");
        return (await response.json()) as Notification[];
      })
      .then((items) => {
        setNotifications(items);
        setNotificationState("ready");
      })
      .catch(() => {
        if (!controller.signal.aborted) setNotificationState("unavailable");
      });
    return () => controller.abort();
  }, [organizationId]);

  return (
    <section
      className="rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)]"
      aria-labelledby="action-center-heading"
    >
      <div className="border-b border-[var(--color-border)] px-5 py-4">
        <h2 id="action-center-heading" className="font-semibold text-[var(--color-text)]">
          Action center
        </h2>
      </div>
      <div className="p-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
          My tasks
        </h3>
        {taskState === "loading" ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]" role="status">
            Loading tasks…
          </p>
        ) : null}
        {taskState === "unavailable" ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
            Tasks are unavailable for your current role.
          </p>
        ) : null}
        {taskState === "ready" && tasks.length === 0 ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]">No assigned tasks.</p>
        ) : null}
        {tasks.length > 0 && (
          <ul className="mt-2 divide-y divide-[var(--color-border)]">
            {tasks.map((task) => (
              <li key={task.id} className="py-2">
                <p className="text-sm font-medium text-[var(--color-text)]">{task.title}</p>
                <p className="text-xs text-[var(--color-text-muted)]">
                  {task.priority} · {task.status}
                  {task.due_at ? ` · Due ${new Date(task.due_at).toLocaleDateString()}` : ""}
                </p>
                <Link
                  to={`/t/${orgSlug}/workflows?tab=tasks&task=${encodeURIComponent(task.id)}`}
                  className="mt-1 inline-block rounded-sm text-xs font-medium text-[var(--color-action)] underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                >
                  Open workflow tasks
                </Link>
              </li>
            ))}
          </ul>
        )}
        <h3 className="mt-5 text-xs font-semibold uppercase tracking-wide text-[var(--color-text-muted)]">
          Notifications
        </h3>
        {notificationState === "loading" ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]" role="status">
            Loading notifications…
          </p>
        ) : null}
        {notificationState === "unavailable" ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]">
            Notifications are unavailable for this session.
          </p>
        ) : null}
        {notificationState === "ready" && notifications.length === 0 ? (
          <p className="mt-2 text-sm text-[var(--color-text-secondary)]">No new notifications.</p>
        ) : null}
        {notifications.length > 0 && (
          <ul className="mt-2 divide-y divide-[var(--color-border)]">
            {notifications.map((notification) => (
              <li key={notification.notification_id} className="py-2">
                <p className="text-sm font-medium text-[var(--color-text)]">{notification.title}</p>
                <p className="text-xs text-[var(--color-text-secondary)]">{notification.body}</p>
              </li>
            ))}
          </ul>
        )}
        {documentsHref && (
          <Link
            to={documentsHref}
            className="mt-4 inline-flex rounded-lg border border-[var(--color-border)] px-3 py-2 text-sm font-medium text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Open documents
          </Link>
        )}
      </div>
    </section>
  );
}
