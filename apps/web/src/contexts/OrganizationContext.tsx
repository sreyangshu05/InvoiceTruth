import { useEffect, useState, type ReactNode } from "react";

import { readCsrfToken } from "@/auth";
import { useAuth } from "@/contexts/useAuth";
import {
  OrganizationContext,
  type Membership,
  type Organization,
  type OrganizationContextType,
} from "@/contexts/OrganizationContext.shared";

export type {
  Membership,
  Organization,
  OrganizationContextType,
} from "@/contexts/OrganizationContext.shared";

export function OrganizationContextProvider({ children }: { children: ReactNode }) {
  const { authenticated, loading: authLoading, organizationId: sessionOrganizationId } = useAuth();
  const [state, setState] = useState<Omit<OrganizationContextType, "switchOrganization">>({
    activeOrganization: null,
    organizations: {},
    memberships: [],
    loading: true,
    error: null,
  });

  useEffect(() => {
    if (authLoading) return;
    if (!authenticated) {
      setState({
        activeOrganization: null,
        organizations: {},
        memberships: [],
        loading: false,
        error: null,
      });
      return;
    }

    let cancelled = false;
    async function loadMemberships() {
      try {
        const response = await fetch("/api/v1/organizations/users/me/memberships", {
          credentials: "include",
        });
        if (!response.ok) throw new Error("Organization memberships are unavailable.");

        const data = (await response.json()) as {
          items: Array<Membership & { organization: Organization }>;
        };
        const organizations: Record<string, Organization> = {};
        for (const membership of data.items) {
          if (membership.status === "active" && membership.organization.status === "active") {
            organizations[membership.organization_id] = membership.organization;
          }
        }

        if (cancelled) return;
        const memberships = data.items.filter(
          (membership) =>
            membership.status === "active" && organizations[membership.organization_id],
        );
        const activeOrganization = sessionOrganizationId
          ? (organizations[sessionOrganizationId] ?? null)
          : memberships.length === 1
            ? organizations[memberships[0].organization_id]
            : null;
        setState({
          activeOrganization,
          organizations,
          memberships,
          loading: false,
          error: null,
        });
      } catch {
        if (!cancelled) {
          setState({
            activeOrganization: null,
            organizations: {},
            memberships: [],
            loading: false,
            error: "Organization access could not be verified. Try again later.",
          });
        }
      }
    }

    setState((current) => ({ ...current, loading: true, error: null }));
    void loadMemberships();
    return () => {
      cancelled = true;
    };
  }, [authenticated, authLoading, sessionOrganizationId]);

  async function switchOrganization(organizationId: string): Promise<void> {
    const membership = state.memberships.find(
      (item) => item.organization_id === organizationId && item.status === "active",
    );
    const organization = state.organizations[organizationId];
    if (!membership || !organization || organization.status !== "active") {
      throw new Error("You do not have access to that organization.");
    }
    const csrf = readCsrfToken();
    if (!csrf) throw new Error("Your session could not be verified. Reload and try again.");
    const response = await fetch("/api/v1/auth/organizations/switch", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: JSON.stringify({ organization_id: organizationId }),
    });
    if (!response.ok) throw new Error("The server could not switch organizations.");
    setState((current) => ({ ...current, activeOrganization: organization }));
  }

  return (
    <OrganizationContext.Provider value={{ ...state, switchOrganization }}>
      {children}
    </OrganizationContext.Provider>
  );
}
