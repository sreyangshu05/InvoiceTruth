// InvoiceTruth User Profile Menu
//
// P05-007 — User Profile Menu, Account Actions & Session Integration
//
// STATUS: Implemented against the existing frontend foundation.
//
// Profile menu provides account actions and sign-out. Session invalidation
// is server-side; the frontend clears local state on sign-out.
//

import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";
import type { User } from "@/auth";
import { IconSignOut, IconUser, IconChevronDown } from "@/components/icons";

export function UserProfileMenu({ user }: { user: User | null }) {
  const { signOut } = useAuth();
  const { activeOrganization } = useOrganization();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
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

  const handleSignOut = async () => {
    setError(null);
    try {
      await signOut();
      setOpen(false);
      navigate("/login");
    } catch {
      setError("Sign out could not be completed. Your current session is still active.");
    }
  };

  return (
    <div ref={menuRef} className="relative inline-block">
      <button
        type="button"
        ref={triggerRef}
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-haspopup="menu"
        className="flex items-center gap-2 rounded-[var(--radius-md)] border border-[var(--color-border)] bg-[var(--color-surface)] px-2.5 py-1.5 text-sm text-[var(--color-text)] hover:bg-[var(--color-surface-subtle)] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--color-focus)] transition-colors"
      >
        <IconUser className="w-4 h-4" />
        <span className="hidden sm:inline">{user?.email}</span>
        <IconChevronDown className="w-3 h-3" />
      </button>
      {open && (
        <div
          className="absolute right-0 top-full z-40 mt-2 w-56 rounded-xl border border-[var(--color-border)] bg-[var(--color-surface)] py-1 shadow-lg"
          role="menu"
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false);
              if (activeOrganization) navigate(`/t/${activeOrganization.slug}/account`);
            }}
            disabled={!activeOrganization}
            className="flex w-full items-center gap-2 px-3 py-2 text-sm text-[var(--color-text-secondary)] hover:bg-[var(--color-surface-subtle)] disabled:cursor-not-allowed disabled:text-[var(--color-text-muted)]"
          >
            <IconUser className="w-4 h-4" />
            <span>Account & organizations</span>
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={handleSignOut}
            className="flex items-center gap-2 w-full px-3 py-2 text-sm text-[var(--color-blocking-text)] hover:bg-[var(--color-blocking-surface)]"
          >
            <IconSignOut className="w-4 h-4" />
            <span>Sign out</span>
          </button>
        </div>
      )}
      {error && (
        <p className="max-w-56 text-xs text-[var(--color-blocking-text)]" role="alert">
          {error}
        </p>
      )}
    </div>
  );
}
