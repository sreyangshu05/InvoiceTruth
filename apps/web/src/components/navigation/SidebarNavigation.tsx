import { useEffect, useState } from "react";
import { NavLink } from "react-router";

import { IconChevronDown } from "@/components/icons";
import { NAVIGATION_GROUPS } from "@/components/navigation/navigationConfig";
import { hasAnyPermission } from "@/lib/permissions";
import { apiClient } from "@/lib/api";

export function SidebarNavigation({
  orgSlug,
  capabilities,
  onNavigate,
  collapsed,
  onCollapsedChange,
}: {
  orgSlug: string;
  capabilities: ReadonlySet<string>;
  onNavigate?: () => void;
  collapsed?: boolean;
  onCollapsedChange?: (collapsed: boolean) => void;
}) {
  const [localCollapsed, setLocalCollapsed] = useState(() => {
    try {
      return window.localStorage.getItem("invoicetruth.navigation.collapsed") === "true";
    } catch {
      return false;
    }
  });
  const [adminControlAvailable, setAdminControlAvailable] = useState(false);
  useEffect(() => {
    let active = true;
    apiClient
      .get<{ sections?: unknown[] }>("/admin/navigation")
      .then(({ data }) => {
        if (active) setAdminControlAvailable(Boolean(data.sections?.length));
      })
      .catch(() => {
        if (active) setAdminControlAvailable(false);
      });
    return () => {
      active = false;
    };
  }, []);
  const isCollapsed = collapsed ?? localCollapsed;
  const visibleGroups = NAVIGATION_GROUPS.map((group) => ({
    ...group,
    items: group.items.filter((item) => hasAnyPermission(capabilities, item.permission)),
  })).filter((group) => group.items.length > 0);

  function toggleNavigation() {
    const next = !isCollapsed;
    if (onCollapsedChange) onCollapsedChange(next);
    else {
      setLocalCollapsed(next);
      try {
        window.localStorage.setItem("invoicetruth.navigation.collapsed", String(next));
      } catch {
        // Navigation still works when browser storage is unavailable.
      }
    }
  }

  return (
    <nav aria-label="Main navigation" className="flex flex-col gap-1 p-4">
      <button
        type="button"
        onClick={toggleNavigation}
        aria-expanded={!isCollapsed}
        aria-label={isCollapsed ? "Expand navigation" : "Collapse navigation"}
        className={`flex w-full items-center rounded-lg border border-[var(--color-border)] bg-[var(--color-surface)] px-3 py-2 text-sm text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] ${isCollapsed ? "justify-center" : "justify-between"}`}
      >
        {!isCollapsed && <span className="font-medium">Collapse navigation</span>}
        <IconChevronDown
          aria-hidden="true"
          className={`h-4 w-4 transition-transform ${isCollapsed ? "-rotate-90" : "rotate-90"}`}
        />
      </button>
      {visibleGroups.map((group) => (
        <section key={group.label} className="mt-4">
          {!isCollapsed && (
            <h2 className="mb-2 px-1 text-[10px] font-semibold uppercase tracking-wider text-[var(--color-text-muted)]">
              {group.label}
            </h2>
          )}
          {group.items.map((item) => {
            const to = item.href.replace("{orgSlug}", orgSlug);
            return (
              <NavLink
                key={item.label}
                to={to}
                onClick={onNavigate}
                title={isCollapsed ? item.label : undefined}
                aria-label={isCollapsed ? item.label : undefined}
                className={({ isActive }) =>
                  `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] ${isCollapsed ? "justify-center px-2" : ""} ${isActive ? "bg-[var(--color-action)] text-[var(--color-action-text)]" : "text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text)]"}`
                }
              >
                <span aria-hidden="true">{item.icon}</span>
                {!isCollapsed && <span>{item.label}</span>}
              </NavLink>
            );
          })}
          {group.label === "Administration" && adminControlAvailable && (
            <NavLink
              to="/admin-control"
              onClick={onNavigate}
              title={isCollapsed ? "AdminControl" : undefined}
              aria-label={isCollapsed ? "AdminControl" : undefined}
              className={({ isActive }) =>
                `flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left text-sm transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] ${isCollapsed ? "justify-center px-2" : ""} ${isActive ? "bg-[var(--color-action)] text-[var(--color-action-text)]" : "text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text)]"}`
              }
            >
              <span aria-hidden="true">AC</span>
              {!isCollapsed && <span>AdminControl</span>}
            </NavLink>
          )}
        </section>
      ))}
    </nav>
  );
}
