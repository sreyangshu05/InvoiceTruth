// Frontend authentication module.
//
// P04-002 - Identity Database Schema & User Entity Implementation
//
// STATUS: Implemented against the existing frontend foundation.
//
// No identity provider is configured yet, so sign-in is unavailable in this
// foundation. This module provides the client-side types and API helpers that
// will call the backend /api/v1/users and /api/v1/auth endpoints once an OIDC
// provider is selected and the session store is wired.
//
// Never store tokens in browser storage. Session is managed via HttpOnly
// cookies by the backend.

export type User = {
  id: string;
  email: string;
  account_status: "active" | "suspended" | "closed";
  verification_state: "unverified" | "verified";
  created_at: string;
  updated_at: string;
  last_login_at: string | null;
};

export type AuthState = {
  authenticated: boolean;
  user: User | null;
  loading: boolean;
  organizationId: string | null;
};

export const initialAuthState: AuthState = {
  authenticated: false,
  user: null,
  loading: false,
  organizationId: null,
};

export function readCsrfToken(): string | null {
  const cookieName = "invoicetruth_session_csrf=";
  const cookie = document.cookie
    .split(";")
    .map((part) => part.trim())
    .find((part) => part.startsWith(cookieName));
  return cookie ? decodeURIComponent(cookie.slice(cookieName.length)) : null;
}

export async function fetchSession(): Promise<{
  authenticated: boolean;
  user_id?: string | null;
  organization_id?: string | null;
}> {
  const response = await fetch("/api/v1/auth/session", {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    return { authenticated: false, organization_id: null };
  }
  return (await response.json()) as {
    authenticated: boolean;
    user_id?: string | null;
    organization_id?: string | null;
  };
}

export async function fetchCurrentUser(): Promise<User | null> {
  const response = await fetch("/api/v1/users/me", {
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    return null;
  }
  return (await response.json()) as User;
}

export async function signOut(): Promise<void> {
  const csrf = readCsrfToken();
  const response = await fetch("/api/v1/auth/logout", {
    method: "POST",
    credentials: "include",
    headers: csrf ? { "X-CSRF-Token": csrf } : {},
  });
  if (!response.ok) throw new Error("The server could not revoke the session.");
}
