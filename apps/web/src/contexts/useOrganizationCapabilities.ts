import { useEffect, useState } from "react";

import { readCsrfToken } from "@/auth";
import { useAuth } from "@/contexts/useAuth";
import { useOrganization } from "@/contexts/useOrganization";

type Snapshot = { key: string; items: string[]; error: string | null };

export function useOrganizationCapabilities() {
  const { authenticated, user } = useAuth();
  const { activeOrganization } = useOrganization();
  const organizationId = activeOrganization?.id ?? null;
  const sessionKey = readCsrfToken();
  const key =
    authenticated && organizationId && user?.id && sessionKey
      ? `${user.id}:${organizationId}:${sessionKey}`
      : null;
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null);
  const current = snapshot?.key === key ? snapshot : null;

  useEffect(() => {
    if (!authenticated || !key || !organizationId) return;
    const controller = new AbortController();
    fetch(`/api/v1/organizations/${organizationId}/capabilities`, {
      credentials: "include",
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw new Error("Workspace permissions could not be loaded.");
        return (await response.json()) as { items: string[] };
      })
      .then((data) => setSnapshot({ key, items: data.items, error: null }))
      .catch((cause: unknown) => {
        if (!controller.signal.aborted) {
          setSnapshot({
            key,
            items: [],
            error:
              cause instanceof Error ? cause.message : "Workspace permissions could not be loaded.",
          });
        }
      });
    return () => controller.abort();
  }, [authenticated, key, organizationId]);

  return {
    capabilities: new Set(current?.items ?? []),
    loading: Boolean(authenticated && organizationId && !current),
    error: current?.error ?? null,
  };
}
