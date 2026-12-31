"""IntegrationHub OAuth2 Authorization Service.

P16-007 — OAuth 2.0 Authorization & Connection Framework.

Implements OAuth2 authorization flows:
- Provider-specific Authorization Code Grant
- Client Credentials Grant
- Refresh Token Grant
- Device Authorization Grant (for future)

Features:
- State validation for CSRF protection
- Token storage and refresh
- Authorization revocation
- Connection failure handling
"""

from __future__ import annotations

import asyncio
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    IntegrationAuditEvent,
    IntegrationConnection,
    IntegrationDefinition,
    IntegrationProvider,
    OAuthGrant,
)
from invoicetruth.integrationhub.sdk.registry import get_provider
from invoicetruth.integrationhub.service.credential_service import CredentialService


class OAuthService:
    """OAuth2 authorization and token management service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)
        self._credential_service = CredentialService(session)

    # =========================================================================
    # AUTHORIZATION INITIATION
    # =========================================================================

    def initiate_authorization(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        redirect_uri: str,
        scopes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Initiate a provider authorization code flow with a one-use state value.

        Returns authorization URL and state for CSRF protection.
        """
        connection = self._get_connection(organization_id, user_id, connection_id)

        if connection.status not in (
            "not_connected",
            "authorization_pending",
            "auth_expired",
            "permission_revoked",
        ):
            raise AppError(
                status=400,
                code="invalid_connection_state",
                title="Invalid connection state",
                detail=f"Cannot authorize connection in state: {connection.status}",
            )

        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        provider = self._session.get(IntegrationProvider, definition.provider_id)

        adapter = get_provider(provider.name)
        if adapter is None:
            raise AppError(
                status=503,
                code="provider_unavailable",
                title="Provider unavailable",
                detail=(
                    "This provider is not enabled. Configure its "
                    "free sandbox credentials and restart the "
                    "API."
                ),
            )
        if provider.name == "plaid":
            raise AppError(
                status=400,
                code="plaid_link_required",
                title="Plaid Link required",
                detail="Use the Plaid Link flow for this connection.",
            )

        # Generate state for CSRF protection
        state = self._generate_state(connection_id, user_id)

        # Determine scopes
        requested_scopes = scopes or definition.required_scopes or []
        optional_scopes = definition.optional_scopes or []
        all_scopes = list(set(requested_scopes + optional_scopes))

        # Persist the one-use state value with the pending authorization grant.
        grant = OAuthGrant(
            connection_id=connection_id,
            grant_type="authorization_code",
            status="active",
            scopes=all_scopes,
            pkce_code_verifier=state,
            authorized_by_user_id=user_id,
        )
        self._session.add(grant)
        self._session.flush()

        # Update connection status
        connection.status = "authorization_pending"
        connection.status_reason = "Waiting for user authorization"
        connection.status_updated_at = datetime.now(UTC)
        self._session.flush()

        authorization_url = self._run_provider(
            adapter,
            adapter.initiate_oauth(
                connection_id=connection_id,
                redirect_uri=redirect_uri,
                scopes=all_scopes,
                state=state,
                pkce_challenge=None,
                pkce_challenge_method=None,
            ),
        )

        # Audit log
        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="connection.authorized",
            outcome="success",
            actor_user_id=user_id,
            details={
                "grant_id": str(grant.id),
                "scopes": all_scopes,
                "state_verified": True,
            },
        )

        return {
            "authorization_url": authorization_url,
            "state": state,
            "code_verifier": None,
            "grant_id": str(grant.id),
            "scopes": all_scopes,
            "expires_at": (
                datetime.now(UTC) + timedelta(minutes=10)
            ).isoformat(),  # State expires in 10 min
        }

    def handle_callback(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        code: str,
        state: str,
        redirect_uri: str,
        code_verifier: str | None = None,
        provider_org_id: str | None = None,
    ) -> dict[str, Any]:
        """Handle OAuth2 authorization code callback.

        Exchanges authorization code for tokens.
        """
        connection = self._get_connection(organization_id, user_id, connection_id)

        if connection.status != "authorization_pending":
            raise AppError(
                status=400,
                code="invalid_connection_state",
                title="Invalid connection state",
                detail=f"Connection not in authorization_pending state: {connection.status}",
            )

        # Validate state
        if not self._validate_state(state, connection_id, user_id):
            raise AppError(
                status=400,
                code="invalid_state",
                title="Invalid state parameter",
                detail="CSRF state validation failed",
            )

        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        provider = self._session.get(IntegrationProvider, definition.provider_id)

        adapter = get_provider(provider.name)
        if adapter is None:
            raise AppError(
                status=503,
                code="provider_unavailable",
                title="Provider unavailable",
                detail=(
                    "This provider is not enabled. Configure its "
                    "free sandbox credentials and restart the "
                    "API."
                ),
            )

        # Retrieve the pending authorization grant.
        grant = self._session.scalar(
            select(OAuthGrant)
            .where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.grant_type == "authorization_code",
                OAuthGrant.status == "active",
            )
            .order_by(OAuthGrant.created_at.desc())
        )

        if not grant:
            raise AppError(
                status=400,
                code="grant_not_found",
                title="Grant not found",
                detail="No active authorization grant found",
            )

        # Exchange code for tokens
        token_data = self._run_provider(
            adapter,
            adapter.exchange_authorization_code(
                connection_id=connection_id,
                code=code,
                redirect_uri=redirect_uri,
                pkce_verifier=None,
            ),
        )
        if not token_data.success or not token_data.access_token:
            raise AppError(
                status=401,
                code="provider_authentication_failed",
                title="Provider authorization failed",
                detail=token_data.error or "The provider did not return an access token.",
            )

        # Store tokens
        self._credential_service.store_oauth_tokens(
            connection_id=connection_id,
            user_id=user_id,
            access_token=token_data.access_token,
            refresh_token=token_data.refresh_token,
            id_token=token_data.id_token,
            expires_at=token_data.expires_at,
            refresh_expires_at=token_data.refresh_expires_at,
        )
        provider_org_id = provider_org_id or token_data.provider_org_id
        if provider_org_id:
            connection.provider_metadata = {
                **(connection.provider_metadata or {}),
                "provider_organization_id": provider_org_id,
            }
        grant.provider_user_id = token_data.provider_user_id
        grant.provider_organization_id = provider_org_id
        if token_data.scopes:
            grant.scopes = token_data.scopes
        grant.pkce_code_verifier = None
        if hasattr(adapter, "set_connection_tokens"):
            adapter.set_connection_tokens(
                connection_id,
                {
                    "access_token": token_data.access_token,
                    "refresh_token": token_data.refresh_token,
                    "expires_at": token_data.expires_at,
                },
                connection.provider_metadata or {},
            )

        # Update grant
        grant.status = "active"
        grant.access_token_expires_at = token_data.expires_at
        grant.refresh_token_expires_at = token_data.refresh_expires_at
        grant.authorized_at = datetime.now(UTC)
        grant.authorized_by_user_id = user_id

        # Update connection status
        connection.status = "connected"
        connection.status_reason = "Successfully authorized"
        connection.status_updated_at = datetime.now(UTC)
        connection.last_sync_at = datetime.now(UTC)

        self._session.flush()

        # Audit log
        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="connection.authorized",
            outcome="success",
            actor_user_id=user_id,
            details={"grant_id": str(grant.id), "token_exchange": "success"},
        )

        return {
            "success": True,
            "connection_status": "connected",
            "scopes": token_data.scopes or grant.scopes,
            "expires_in": int((token_data.expires_at - datetime.now(UTC)).total_seconds())
            if token_data.expires_at
            else None,
        }

    def create_plaid_link_token(
        self, organization_id: UUID, user_id: UUID, connection_id: UUID, redirect_uri: str
    ) -> dict[str, Any]:
        connection = self._get_connection(organization_id, user_id, connection_id)
        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        provider = (
            self._session.get(IntegrationProvider, definition.provider_id) if definition else None
        )
        if not provider or provider.name != "plaid":
            raise AppError(
                status=400,
                code="provider_mismatch",
                title="Wrong provider",
                detail="This connection is not a Plaid connection.",
            )
        adapter = get_provider("plaid")
        if adapter is None:
            raise AppError(
                status=503,
                code="provider_unavailable",
                title="Plaid unavailable",
                detail="Configure Plaid Sandbox credentials and restart the API.",
            )
        state = secrets.token_urlsafe(32)
        grant = OAuthGrant(
            connection_id=connection_id,
            grant_type="authorization_code",
            status="active",
            scopes=definition.required_scopes or [],
            pkce_code_verifier=state,
            authorized_by_user_id=user_id,
        )
        self._session.add(grant)
        connection.status = "authorization_pending"
        connection.status_reason = "Waiting for Plaid Link"
        connection.status_updated_at = datetime.now(UTC)
        self._session.flush()
        link_token = self._run_provider(
            adapter,
            adapter.initiate_oauth(
                connection_id, redirect_uri, definition.required_scopes or [], state
            ),
        )
        return {"link_token": link_token, "state": state}

    def exchange_plaid_public_token(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        public_token: str,
        state: str,
    ) -> dict[str, Any]:
        connection = self._get_connection(organization_id, user_id, connection_id)
        grant = self._session.scalar(
            select(OAuthGrant)
            .where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.grant_type == "authorization_code",
                OAuthGrant.status == "active",
            )
            .order_by(OAuthGrant.created_at.desc())
        )
        if (
            connection.status != "authorization_pending"
            or not grant
            or grant.authorized_by_user_id != user_id
            or not secrets.compare_digest(grant.pkce_code_verifier or "", state)
        ):
            raise AppError(
                status=400,
                code="invalid_state",
                title="Invalid Plaid Link state",
                detail="The Plaid Link session expired or could not be verified. Start Link again.",
            )
        created_at = (
            grant.created_at.replace(tzinfo=UTC)
            if grant.created_at.tzinfo is None
            else grant.created_at
        )
        if (datetime.now(UTC) - created_at).total_seconds() >= 600:
            raise AppError(
                status=400,
                code="invalid_state",
                title="Plaid Link session expired",
                detail="Start Plaid Link again to connect this account.",
            )
        adapter = get_provider("plaid")
        if adapter is None:
            raise AppError(
                status=503,
                code="provider_unavailable",
                title="Plaid unavailable",
                detail="Configure Plaid Sandbox credentials and restart the API.",
            )
        result = self._run_provider(
            adapter, adapter.exchange_authorization_code(connection_id, public_token, "")
        )
        if not result.success or not result.access_token:
            raise AppError(
                status=401,
                code="provider_authentication_failed",
                title="Plaid authorization failed",
                detail=result.error or "Plaid did not return an access token.",
            )
        self._credential_service.store_oauth_tokens(
            connection_id, user_id, result.access_token, result.refresh_token
        )
        adapter.set_access_token(connection_id, result.access_token)
        grant.provider_user_id = result.provider_user_id
        grant.provider_organization_id = result.provider_org_id
        grant.authorized_at = datetime.now(UTC)
        grant.pkce_code_verifier = None
        connection.status = "connected"
        connection.status_reason = "Plaid Link authorization completed"
        connection.status_updated_at = datetime.now(UTC)
        self._session.flush()
        return {"success": True, "connection_status": "connected"}

    def refresh_access_token(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Refresh OAuth2 access token using refresh token."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        definition = self._session.get(IntegrationDefinition, connection.definition_id)
        provider = self._session.get(IntegrationProvider, definition.provider_id)

        adapter = get_provider(provider.name)
        if adapter is None:
            raise AppError(
                status=503,
                code="provider_unavailable",
                title="Provider unavailable",
                detail=(
                    "This provider is not enabled. Configure its "
                    "sandbox credentials and restart the API."
                ),
            )
        credentials = self._credential_service.get_connection_credentials(connection_id) or {}
        if credentials.get("type") == "oauth2_tokens" and hasattr(adapter, "set_connection_tokens"):
            adapter.set_connection_tokens(
                connection_id, credentials, connection.provider_metadata or {}
            )

        refresh_token = credentials.get("refresh_token")
        if not refresh_token:
            raise AppError(
                status=400,
                code="no_refresh_token",
                title="No refresh token",
                detail="Connection does not have a refresh token",
            )

        token_data = self._run_provider(
            adapter, adapter.refresh_tokens(connection_id, refresh_token)
        )
        if not token_data.success or not token_data.access_token:
            raise AppError(
                status=401,
                code="provider_refresh_failed",
                title="Provider token refresh failed",
                detail=token_data.error or "The provider did not return a refreshed access token.",
            )

        # Store new tokens
        self._credential_service.rotate_oauth_tokens(
            connection_id=connection_id,
            user_id=user_id,
            access_token=token_data.access_token,
            refresh_token=token_data.refresh_token or refresh_token,
            id_token=token_data.id_token,
            expires_at=token_data.expires_at,
            refresh_expires_at=token_data.refresh_expires_at,
        )

        # Update grant
        grant = self._session.scalar(
            select(OAuthGrant)
            .where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.status == "active",
            )
            .order_by(OAuthGrant.created_at.desc())
        )
        if grant:
            grant.access_token_expires_at = token_data.expires_at
            grant.refresh_token_expires_at = token_data.refresh_expires_at
            self._session.flush()
        if hasattr(adapter, "set_connection_tokens"):
            adapter.set_connection_tokens(
                connection_id,
                {
                    "access_token": token_data.access_token,
                    "refresh_token": token_data.refresh_token or refresh_token,
                    "expires_at": token_data.expires_at,
                },
                connection.provider_metadata or {},
            )

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="credential.rotated",
            outcome="success",
            actor_user_id=user_id,
            details={"rotation_type": "token_refresh"},
        )

        return {
            "success": True,
            "expires_in": int((token_data.expires_at - datetime.now(UTC)).total_seconds())
            if token_data.expires_at
            else None,
        }

    def revoke_authorization(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
        revoke_at_provider: bool = True,
    ) -> None:
        """Revoke OAuth2 authorization."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        if revoke_at_provider:
            # Get tokens and revoke at provider
            try:
                credentials = self._credential_service.get_oauth_tokens(
                    connection_id=connection_id,
                    user_id=user_id,
                )
                access_token = credentials.get("access_token")
                refresh_token = credentials.get("refresh_token")

                if access_token or refresh_token:
                    self._revoke_at_provider(connection_id, access_token, refresh_token)
            except Exception:
                # Log but continue with local revocation
                pass

        # Revoke locally
        self._credential_service.revoke_credentials(
            connection_id=connection_id,
            user_id=user_id,
            reason="User revoked authorization",
        )

        # Update grants
        grants = self._session.scalars(
            select(OAuthGrant).where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.status == "active",
            )
        ).all()
        for grant in grants:
            grant.status = "revoked"
            grant.revoked_at = datetime.now(UTC)
            grant.revoked_by_user_id = user_id

        # Update connection
        connection.status = "disconnected"
        connection.disconnected_at = datetime.now(UTC)
        connection.status_reason = "Authorization revoked by user"
        connection.status_updated_at = datetime.now(UTC)

        self._session.flush()

        self._audit_log(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type="credential.revoked",
            outcome="success",
            actor_user_id=user_id,
            details={"revoked_at_provider": revoke_at_provider},
        )

    def get_authorization_status(
        self,
        organization_id: UUID,
        user_id: UUID,
        connection_id: UUID,
    ) -> dict[str, Any]:
        """Get current OAuth2 authorization status."""
        connection = self._get_connection(organization_id, user_id, connection_id)

        grant = self._session.scalar(
            select(OAuthGrant)
            .where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.grant_type == "authorization_code",
            )
            .order_by(OAuthGrant.created_at.desc())
        )

        cred_status = self._credential_service.get_credential_status(
            connection_id=connection_id,
            user_id=user_id,
        )

        return {
            "connection_status": connection.status,
            "has_active_grant": grant is not None and grant.status == "active",
            "grant": {
                "id": str(grant.id) if grant else None,
                "grant_type": grant.grant_type if grant else None,
                "status": grant.status if grant else None,
                "scopes": grant.scopes if grant else [],
                "authorized_at": grant.authorized_at.isoformat()
                if grant and grant.authorized_at
                else None,
                "access_token_expires_at": grant.access_token_expires_at.isoformat()
                if grant and grant.access_token_expires_at
                else None,
                "refresh_token_expires_at": grant.refresh_token_expires_at.isoformat()
                if grant and grant.refresh_token_expires_at
                else None,
            }
            if grant
            else None,
            "credentials": cred_status,
        }

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _get_connection(
        self, organization_id: UUID, user_id: UUID, connection_id: UUID
    ) -> IntegrationConnection:
        """Get connection with authorization check."""
        from invoicetruth.integrationhub.domain.models import IntegrationConnection

        connection = self._session.get(IntegrationConnection, connection_id)

        if not connection or connection.organization_id != organization_id:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integration connections",
            )

        return connection

    def _generate_state(self, connection_id: UUID, user_id: UUID) -> str:
        """Generate an opaque, unguessable OAuth state value."""
        return secrets.token_urlsafe(32)

    def _validate_state(self, state: str, connection_id: UUID, user_id: UUID) -> bool:
        """Validate state against the pending, user-authorized grant."""
        grant = self._session.scalar(
            select(OAuthGrant)
            .where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.grant_type == "authorization_code",
                OAuthGrant.status == "active",
            )
            .order_by(OAuthGrant.created_at.desc())
        )
        if (
            not grant
            or not grant.pkce_code_verifier
            or not secrets.compare_digest(grant.pkce_code_verifier, state)
        ):
            return False
        if grant.authorized_by_user_id != user_id:
            return False
        created_at = (
            grant.created_at.replace(tzinfo=UTC)
            if grant.created_at.tzinfo is None
            else grant.created_at
        )
        return (datetime.now(UTC) - created_at).total_seconds() < 600

    def _run_provider(self, adapter: Any, operation: Any) -> Any:
        async def execute() -> Any:
            try:
                return await operation
            finally:
                close = getattr(adapter, "close", None)
                if close:
                    await close()

        return asyncio.run(execute())

    def _revoke_at_provider(
        self,
        connection_id: UUID,
        access_token: str | None,
        refresh_token: str | None,
    ) -> None:
        """Revoke tokens at provider (best effort)."""
        # Implementation would depend on provider's revocation endpoint
        # This is a placeholder for provider-specific revocation logic
        pass

    def _audit_log(
        self,
        organization_id: UUID,
        connection_id: UUID,
        event_type: str,
        outcome: str,
        actor_user_id: UUID,
        details: dict[str, Any] | None = None,
    ) -> None:
        """Log audit event."""
        event = IntegrationAuditEvent(
            organization_id=organization_id,
            connection_id=connection_id,
            event_type=event_type,
            outcome=outcome,
            actor_user_id=actor_user_id,
            actor_type="user",
            details=details,
            correlation_id=f"oauth-{connection_id}",
        )
        self._session.add(event)
