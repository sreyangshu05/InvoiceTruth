// InvoiceTruth Organization Switcher
//
// P05-006 — Organization Switcher & Active Business Identity Integration
//
// STATUS: Implemented against the existing frontend foundation.
//
// Organization switching is a frontend request only; the backend validates
// every operation against the user's current membership.
//

import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { useOrganization } from "@/contexts/useOrganization";
import type { Organization } from "@/contexts/OrganizationContext";
import { IconChevronDown, IconOrganization } from "@/components/icons";

export function OrganizationSwitcher() {
  const { activeOrganization, organizations, switchOrganization, loading } = useOrganization();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [switchError, setSwitchError] = useState<string | null>(null);
  const menuRef = useRef<HTMLDivElement>(null);
  const triggerRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const closeOnOutsideClick = (event: PointerEvent) => {
      if (!menuRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        triggerRef.current?.focus();
      }
    };
    document.addEventListener("pointerdown", closeOnOutsideClick);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsideClick);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  const membershipList = Object.values(organizations).filter((org) => org.status === "active");
  const hasMultiple = membershipList.length > 1;

  const handleSwitch = async (organizationId: string) => {
    setSwitchError(null);
    try {
      await switchOrganization(organizationId);
      const organization = organizations[organizationId];
      setOpen(false);
      if (organization) navigate(`/t/${organization.slug}/dashboard`);
    } catch (error) {
      setSwitchError(
        error instanceof Error ? error.message : "Organization switching is unavailable.",
      );
    }
  };

  if (loading) {
    return (
      <button
        type="button"
        disabled
        className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-1.5 text-xs text-[var(--color-text-muted)] cursor-not-allowed"
      >
        <IconOrganization className="w-3 h-3" />
        <span>Loading&hellip;</span>
      </button>
    );
  }

  if (!hasMultiple) {
    return (
      <div className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-1.5 text-xs text-[var(--color-text-secondary)]">
        <IconOrganization className="w-3 h-3" />
        <span
          className="min-w-0 max-w-28 truncate sm:max-w-44"
          title={activeOrganization?.name ?? membershipList[0]?.name ?? "Organization"}
        >
          {activeOrganization?.name ?? membershipList[0]?.name ?? "Organization"}
        </span>
      </div>
    );
  }

  return (
    <div ref={menuRef} className="relative inline-block">
      <button
        type="button"
        ref={triggerRef}
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2 py-1.5 text-xs text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
      >
        <IconOrganization className="w-3 h-3" />
        <span
          className="min-w-0 max-w-28 truncate sm:max-w-44"
          title={activeOrganization?.name ?? "Choose organization"}
        >
          {activeOrganization?.name ?? "Choose organization"}
        </span>
        <IconChevronDown className="w-3 h-3" />
      </button>
      {open && (
        <div
          className="absolute left-0 top-full z-10 mt-2 w-56 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] py-1 shadow-lg"
          role="menu"
        >
          {membershipList.map((org) => {
            const isActive = org.id === activeOrganization?.id;
            return (
              <button
                key={org.id}
                type="button"
                role="menuitemradio"
                aria-checked={isActive}
                onClick={() => handleSwitch(org.id)}
                className={`flex items-center gap-2 w-full px-3 py-2 text-sm transition-colors ${
                  isActive
                    ? "bg-[var(--color-action)] text-[var(--color-action-text)]"
                    : "text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] hover:text-[var(--color-text)]"
                }`}
              >
                <span className={`flex-1 ${isActive ? "font-medium" : ""}`}>{org.name}</span>
                {isActive && (
                  <span className="w-4 h-4">
                    <svg
                      xmlns="http://www.w3.org/2000/svg"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    >
                      <polyline points="20 6 9 17 4 12" />
                    </svg>
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
      {switchError && (
        <p className="max-w-56 text-xs text-[var(--color-blocking-text)]" role="alert">
          {switchError}
        </p>
      )}
    </div>
  );
}

export function OrganizationIdentity({ organization }: { organization: Organization }) {
  return (
    <div className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface-subtle)] px-2 py-1.5 text-xs text-[var(--color-text-secondary)]">
      <IconOrganization className="w-3 h-3" />
      <span>{organization.name}</span>
    </div>
  );
}
