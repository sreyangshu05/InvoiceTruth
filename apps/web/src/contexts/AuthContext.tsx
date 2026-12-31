// InvoiceTruth Authentication Context
//
// P05-003 / P05-007 — Application Shell & Session Integration
//
// STATUS: Implemented against the existing frontend foundation.
//
// Authentication state is derived from the backend:
//   - GET /api/v1/auth/session (session probe, HttpOnly cookie)
//   - GET /api/v1/users/me (current user profile)
//
// No tokens are stored in browser storage. Session management is server-side.
//

import { useEffect, useState, type ReactNode } from "react";

import { fetchCurrentUser, fetchSession, signOut } from "@/auth";
import { AuthContext, type AuthContextType } from "@/contexts/AuthContext.shared";

export type { User } from "@/auth";

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthContextType>({
    authenticated: false,
    user: null,
    loading: true,
    organizationId: null,
    checkSession: checkSession,
    signOut: handleSignOut,
  });

  async function checkSession() {
    try {
      const session = await fetchSession();
      if (session.authenticated) {
        const user = await fetchCurrentUser();
        if (!user) {
          setState({
            authenticated: false,
            user: null,
            loading: false,
            organizationId: null,
            checkSession,
            signOut: handleSignOut,
          });
          return;
        }
        setState({
          authenticated: true,
          user,
          loading: false,
          organizationId: session.organization_id ?? null,
          checkSession,
          signOut: handleSignOut,
        });
      } else {
        setState({
          authenticated: false,
          user: null,
          loading: false,
          organizationId: null,
          checkSession,
          signOut: handleSignOut,
        });
      }
    } catch {
      setState({
        authenticated: false,
        user: null,
        loading: false,
        organizationId: null,
        checkSession,
        signOut: handleSignOut,
      });
    }
  }

  async function handleSignOut() {
    // Keep local authentication state intact if server-side revocation fails.
    // Clearing only the UI would leave the HttpOnly session cookie valid.
    await signOut();
    setState({
      authenticated: false,
      user: null,
      loading: false,
      organizationId: null,
      checkSession,
      signOut: handleSignOut,
    });
  }

  useEffect(() => {
    void checkSession();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return <AuthContext.Provider value={state}>{children}</AuthContext.Provider>;
}
