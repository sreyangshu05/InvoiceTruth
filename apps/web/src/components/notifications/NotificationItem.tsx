import React from "react";
import { Link, useParams } from "react-router";
import {
  Check,
  ExternalLink,
  AlertCircle,
  Clock,
  FileText,
  AlertTriangle,
  DollarSign,
  Truck,
  Search,
  Shield,
  Settings,
  X,
} from "lucide-react";

interface NotificationItemProps {
  notification: {
    notification_id: string;
    category: string;
    priority: string;
    title: string;
    body: string;
    deep_link: string | null;
    deep_link_target?: string | null;
    deep_link_target_id?: string | null;
    created_at: string;
    status: string;
  };
  onMarkAsRead: (id: string) => void;
  onDismiss: (id: string) => void;
  priorityClass: string;
}

const categoryIcons: Record<string, React.ComponentType<{ className?: string }>> = {
  security: Shield,
  approval: FileText,
  document: FileText,
  payment: DollarSign,
  discrepancy: AlertTriangle,
  delivery: Truck,
  investigation: Search,
  evidence: Shield,
  integration: Settings,
  billing: DollarSign,
  analytics: Search,
  default: AlertCircle,
};

function notificationHref(
  target: string | null | undefined,
  targetId: string | null | undefined,
  orgSlug: string | undefined,
) {
  if (!orgSlug) return null;
  const prefix = `/t/${encodeURIComponent(orgSlug)}`;
  if (target === "document" && targetId)
    return `${prefix}/documents/${encodeURIComponent(targetId)}`;
  if (target === "workflow_task" && targetId) {
    return `${prefix}/workflows?tab=tasks&task=${encodeURIComponent(targetId)}`;
  }
  if (target === "purchase_invoice" && targetId) {
    return `${prefix}/procurement?invoice=${encodeURIComponent(targetId)}`;
  }
  const destinations: Record<string, string> = {
    investigation: `${prefix}/payments/investigation`,
    approval: `${prefix}/workflows?tab=approvals`,
    discrepancy: `${prefix}/discrepancyiq`,
    delivery: `${prefix}/deliveries`,
    payment: `${prefix}/payments`,
    evidence: `${prefix}/evidence`,
    integration: `${prefix}/integrations`,
  };
  return target ? (destinations[target] ?? null) : null;
}

const categoryLabels: Record<string, string> = {
  security: "Security",
  approval: "Approval",
  document: "Document",
  payment: "Payment",
  discrepancy: "Discrepancy",
  delivery: "Delivery",
  investigation: "Investigation",
  evidence: "Evidence",
  integration: "Integration",
  billing: "Billing",
  analytics: "Analytics",
};

export const NotificationItem: React.FC<NotificationItemProps> = ({
  notification,
  onMarkAsRead,
  onDismiss,
  priorityClass,
}) => {
  const { orgSlug } = useParams();
  const CategoryIcon = categoryIcons[notification.category] || categoryIcons.default;
  const categoryLabel = categoryLabels[notification.category] || notification.category;

  const isUnread = notification.status !== "read";
  const timeAgo = getTimeAgo(notification.created_at);
  const href = notificationHref(
    notification.deep_link_target,
    notification.deep_link_target_id,
    orgSlug,
  );

  const handleMarkRead = (e: React.MouseEvent) => {
    e.stopPropagation();
    onMarkAsRead(notification.notification_id);
  };

  const handleDismiss = (e: React.MouseEvent) => {
    e.stopPropagation();
    onDismiss(notification.notification_id);
  };

  return (
    <li
      className={`p-4 hover:bg-gray-50 transition-colors ${
        isUnread ? "bg-blue-50 border-l-4 border-blue-500" : ""
      }`}
    >
      <div className="flex gap-3">
        {/* Priority/Category Indicator */}
        <div className="flex-shrink-0 w-10 h-10 rounded-lg flex items-center justify-center bg-gray-100">
          <CategoryIcon className="w-5 h-5 text-gray-700" />
        </div>

        {/* Content */}
        <div className="flex-1 min-w-0">
          <div className="flex items-start justify-between gap-2">
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2">
                <h4
                  className={`font-medium text-gray-900 truncate ${isUnread ? "font-semibold" : ""}`}
                >
                  {notification.title}
                </h4>
                {isUnread && (
                  <span
                    className="flex-shrink-0 w-2 h-2 rounded-full bg-blue-500"
                    aria-hidden="true"
                  />
                )}
              </div>
              <p className="text-sm text-gray-600 mt-1 line-clamp-2">{notification.body}</p>
              <div className="flex items-center gap-3 mt-2 text-xs text-gray-500">
                <span className="flex items-center gap-1 px-2 py-0.5 rounded-full bg-gray-100">
                  <CategoryIcon className="w-3 h-3" />
                  {categoryLabel}
                </span>
                <span className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  {timeAgo}
                </span>
                {notification.priority !== "normal" && (
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium ${priorityClass}`}>
                    {notification.priority}
                  </span>
                )}
              </div>
            </div>

            {/* Actions */}
            <div className="flex flex-col gap-1 flex-shrink-0">
              {isUnread && (
                <button
                  onClick={handleMarkRead}
                  className="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-blue-50 hover:text-blue-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
                  aria-label="Mark as read"
                  title="Mark as read"
                >
                  <Check className="w-4 h-4" />
                </button>
              )}
              <button
                onClick={handleDismiss}
                className="rounded-lg p-1.5 text-gray-400 transition-colors hover:bg-red-50 hover:text-red-600 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-600"
                aria-label="Dismiss"
                title="Dismiss"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
          </div>

          {/* Deep Link Action */}
          {href && (
            <div className="mt-3 pt-3 border-t border-gray-100">
              <Link
                to={href}
                onClick={(e) => e.stopPropagation()}
                className="inline-flex items-center gap-1 rounded-sm text-sm font-medium text-blue-600 hover:text-blue-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-blue-600"
              >
                View details
                <ExternalLink className="w-3.5 h-3.5" />
              </Link>
            </div>
          )}
        </div>
      </div>
    </li>
  );
};

function getTimeAgo(dateString: string): string {
  const date = new Date(dateString);
  const now = new Date();
  const seconds = Math.floor((now.getTime() - date.getTime()) / 1000);

  if (seconds < 60) return "Just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  if (seconds < 604800) return `${Math.floor(seconds / 86400)}d ago`;

  return date.toLocaleDateString("en-US", { month: "short", day: "numeric" });
}
