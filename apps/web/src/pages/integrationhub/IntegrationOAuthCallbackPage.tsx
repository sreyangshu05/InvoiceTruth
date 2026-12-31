import { useEffect, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { PageFrame } from "@/components/layout";
import { LoadingState } from "@/components/feedback";
import { apiClient } from "@/lib/api";

type PendingOAuth = {
  organizationId: string;
  connectionId: string;
  redirectUri: string;
  codeVerifier: string;
  returnPath: string;
};

export function IntegrationOAuthCallbackPage() {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [error, setError] = useState("");
  const [returnPath, setReturnPath] = useState("/");
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    async function finish() {
      const state = params.get("state") ?? "";
      const code = params.get("code") ?? "";
      const providerError = params.get("error_description") ?? params.get("error");
      const pendingText = state ? sessionStorage.getItem(`integration-oauth:${state}`) : null;
      let pending: PendingOAuth | null = null;
      try {
        pending = pendingText ? (JSON.parse(pendingText) as PendingOAuth) : null;
      } catch {
        pending = null;
      }
      if (providerError) {
        if (state) sessionStorage.removeItem(`integration-oauth:${state}`);
        throw new Error(providerError);
      }
      if (!state || !code || !pending || !pending.connectionId || !pending.organizationId) {
        throw new Error(
          "The provider callback is missing its saved connection state. Start authorization again.",
        );
      }
      if (!pending.returnPath.startsWith("/t/") || !pending.returnPath.includes("/integrations"))
        throw new Error("The saved organization route is invalid. Start authorization again.");
      setReturnPath(pending.returnPath);
      try {
        await apiClient.post(
          `/organizations/${pending.organizationId}/integrationhub/connections/${pending.connectionId}/oauth/callback`,
          {
            code,
            state,
            redirect_uri: pending.redirectUri,
            code_verifier: pending.codeVerifier,
            provider_org_id: params.get("realmId") ?? params.get("tenantId"),
          },
        );
      } finally {
        sessionStorage.removeItem(`integration-oauth:${state}`);
      }
      navigate(pending.returnPath, { replace: true, state: { integrationConnected: true } });
    }
    void finish().catch((reason: unknown) => {
      setError(reason instanceof Error ? reason.message : "Provider authorization failed.");
    });
  }, [navigate, params]);

  return (
    <PageFrame title="Provider authorization">
      {error ? (
        <div
          role="alert"
          className="mx-auto max-w-xl rounded-lg border border-red-300 bg-red-50 p-5 text-red-900"
        >
          <h2 className="font-semibold">Connection could not be completed</h2>
          <p className="mt-2 text-sm">{error}</p>
          <button
            className="mt-4 underline"
            onClick={() => navigate(returnPath, { replace: true })}
          >
            Back to IntegrationHub
          </button>
        </div>
      ) : (
        <LoadingState />
      )}
    </PageFrame>
  );
}
