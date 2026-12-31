import { useEffect, useState } from "react";
import { Link } from "react-router";

type ActivityItem = {
  id: string;
  event_type: string;
  actor_label: string;
  document_id?: string | null;
  target_type?: string | null;
  target_id?: string | null;
  occurred_at: string;
};

type ActivitySnapshot = {
  key: string;
  items: ActivityItem[];
  error: string | null;
};

const EVENT_LABELS: Record<string, string> = {
  "document.uploaded": "uploaded a document",
  "document.metadata.updated": "updated document details",
  "document.archived": "archived a document",
  "document.restored": "restored a document",
  "document.deleted": "deleted a document",
  "document.downloaded": "downloaded a document",
  "document.version.created": "added a document version",
  "document.scan.completed": "completed a document security scan",
  "document.scan.rejected": "rejected a document during security scanning",
  "document.lifecycle.transitioned": "updated a document state",
  "ocr.job.transitioned": "updated document processing",
  "ocr.job.reprocess_triggered": "requested document reprocessing",
  "classification.corrected": "corrected document classification",
  "classification.confirmed": "confirmed document classification",
  "classification.rejected": "rejected document classification",
  "classification.review_started": "started classification review",
  "extraction.field.corrected": "corrected extracted document data",
  "extraction.field.confirmed": "confirmed extracted document data",
  "extraction.field.marked_unreadable": "marked an extracted field unreadable",
  "extraction.field.rejected": "rejected extracted document data",
  "document.review.started": "started a document review",
  "document.review.assigned": "assigned a document review",
  "document.review.completed": "completed a document review",
  "identity.email_verification.requested": "requested email verification",
  "identity.email_verification.completed": "verified an email address",
  "identity.session.created": "signed in",
  "identity.session.rotated": "updated a workspace session",
  "identity.session.revoked": "signed out",
  "organization.created": "created the workspace",
  "organization.invitation.created": "invited a team member",
  "organization.invitation.accepted": "joined the workspace",
  "organization.invitation.revoked": "revoked a team invitation",
  "organization.owner.transferred": "transferred workspace ownership",
  "membership.role.changed": "changed a team member's role",
  "membership.status.changed": "changed a team member's access",
};

function activityHref(item: ActivityItem, orgSlug: string) {
  if (item.target_type === "document" && item.target_id) {
    return `/t/${orgSlug}/documents/${item.target_id}`;
  }
  if (item.target_type === "task" && item.target_id) {
    return `/t/${orgSlug}/workflows?tab=tasks&task=${encodeURIComponent(item.target_id)}`;
  }
  if (item.target_type === "workflow") return `/t/${orgSlug}/workflows?tab=executions`;
  if (item.target_type === "team") return `/t/${orgSlug}/team-members`;
  return null;
}

export function ActivityFeed({
  organizationId,
  orgSlug,
  periodStart,
  periodEnd,
}: {
  organizationId: string;
  orgSlug: string;
  periodStart: string;
  periodEnd: string;
}) {
  const [retryCount, setRetryCount] = useState(0);
  const queryKey =
    periodStart && periodEnd ? `${organizationId}:${periodStart}:${periodEnd}:${retryCount}` : null;
  const [snapshot, setSnapshot] = useState<ActivitySnapshot | null>(null);
  const current = snapshot?.key === queryKey ? snapshot : null;
  const loading = Boolean(queryKey && !current);

  useEffect(() => {
    if (!queryKey) return;
    const controller = new AbortController();
    const query = new URLSearchParams({
      period_start: periodStart,
      period_end: periodEnd,
    });
    fetch(`/api/v1/organizations/${organizationId}/dashboard/activity?${query}`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Activity is unavailable for your current access.");
        return (await response.json()) as { items: ActivityItem[] };
      })
      .then((data) => setSnapshot({ key: queryKey, items: data.items, error: null }))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setSnapshot({
            key: queryKey,
            items: [],
            error:
              cause instanceof Error
                ? cause.message
                : "Activity is unavailable for your current access.",
          });
        }
      });
    return () => controller.abort();
  }, [organizationId, periodEnd, periodStart, queryKey]);

  return (
    <section
      className="rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)]"
      aria-labelledby="recent-activity-heading"
    >
      <div className="border-b border-[var(--color-border)] p-4">
        <h2
          id="recent-activity-heading"
          className="text-[14px] font-semibold text-[var(--color-text)]"
        >
          Recent Activity
        </h2>
      </div>
      {!queryKey ? (
        <p className="p-6 text-sm text-[var(--color-text-secondary)]">
          Choose a UTC date range and apply it to view workspace activity.
        </p>
      ) : loading ? (
        <p className="p-6 text-sm text-[var(--color-text-secondary)]" role="status">
          Loading activity…
        </p>
      ) : current?.error ? (
        <div className="flex flex-wrap items-center justify-between gap-3 p-6">
          <p className="text-sm text-[var(--color-blocking-text)]" role="status">
            {current.error}
          </p>
          <button
            type="button"
            onClick={() => setRetryCount((count) => count + 1)}
            className="rounded-[var(--radius-md)] border border-[var(--color-border)] px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
          >
            Retry
          </button>
        </div>
      ) : current?.items.length ? (
        <ul className="divide-y divide-[var(--color-border)]" aria-label="Workspace activity">
          {current.items.map((item) => (
            <li key={item.id} className="flex flex-wrap items-center justify-between gap-2 p-4">
              <div className="min-w-0">
                <p className="text-sm text-[var(--color-text)]">
                  <span className="font-medium">{item.actor_label}</span>{" "}
                  {EVENT_LABELS[item.event_type] ??
                    (item.event_type.startsWith("workflow.")
                      ? item.event_type.slice("workflow.".length).replaceAll("_", " ")
                      : "recorded a workspace event")}
                </p>
                <time
                  className="text-xs text-[var(--color-text-muted)]"
                  dateTime={item.occurred_at}
                >
                  {new Intl.DateTimeFormat(undefined, {
                    dateStyle: "medium",
                    timeStyle: "short",
                    timeZone: "UTC",
                  }).format(new Date(item.occurred_at))}{" "}
                  UTC
                </time>
              </div>
              {activityHref(item, orgSlug) && (
                <Link
                  to={activityHref(item, orgSlug)!}
                  className="rounded-sm text-sm text-[var(--color-action)] underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)]"
                >
                  {item.target_type === "document"
                    ? "Open document"
                    : item.target_type === "team"
                      ? "Open team"
                      : item.target_type === "task"
                        ? "Open task"
                        : "Open workflow"}
                </Link>
              )}
            </li>
          ))}
        </ul>
      ) : (
        <p className="p-6 text-sm text-[var(--color-text-secondary)]" role="status">
          No successful workspace activity in this period.
        </p>
      )}
    </section>
  );
}
