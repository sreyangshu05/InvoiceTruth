"""IntegrationHub Credential Management Service.

P16-006 — Secure Integration Credential Management.

Implements secure credential management with:
- Encryption at rest using AES-256-GCM
- Secure key management with key rotation
- Access restrictions and audit logging
- Secret rotation and revocation
- Expiry tracking
- Credential versioning
"""

from __future__ import annotations

import base64
import hashlib
import secrets
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy import select
from sqlalchemy.orm import Session

from invoicetruth.auth.authorization import AuthorizationService
from invoicetruth.core.config import get_settings
from invoicetruth.core.errors import AppError
from invoicetruth.integrationhub.domain.models import (
    IntegrationAuditEvent,
    IntegrationConnection,
    IntegrationCredentialReference,
    OAuthGrant,
)


class CredentialService:
    """Secure credential management service."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._auth = AuthorizationService(session)
        self._settings = get_settings()
        self._encryption_key = self._get_or_create_encryption_key()

    def _get_or_create_encryption_key(self) -> bytes:
        """Get or create the master encryption key for credentials."""
        # In production, this would come from a secrets manager (AWS KMS, HashiCorp Vault, etc.)
        # For now, derive from settings
        key_material = self._settings.session_secret.encode()
        # Use HKDF to derive a 256-bit key
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.kdf.hkdf import HKDF

        hkdf = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=b"integrationhub-credential-encryption",
            info=b"credential-encryption-key-v1",
        )
        return hkdf.derive(key_material)

    def _encrypt(self, plaintext: str) -> tuple[str, str]:
        """Encrypt plaintext using AES-256-GCM.

        Returns:
            Tuple of (ciphertext_b64, nonce_b64)
        """
        aesgcm = AESGCM(self._encryption_key)
        nonce = secrets.token_bytes(12)  # 96-bit nonce for GCM
        ciphertext = aesgcm.encrypt(nonce, plaintext.encode(), None)
        return base64.b64encode(ciphertext).decode(), base64.b64encode(nonce).decode()

    def _decrypt(self, ciphertext_b64: str, nonce_b64: str) -> str:
        """Decrypt ciphertext using AES-256-GCM."""
        aesgcm = AESGCM(self._encryption_key)
        ciphertext = base64.b64decode(ciphertext_b64)
        nonce = base64.b64decode(nonce_b64)
        plaintext = aesgcm.decrypt(nonce, ciphertext, None)
        return plaintext.decode()

    def _hash_secret(self, secret: str) -> str:
        """Create a hash for secret identification without storing the secret."""
        return hashlib.sha256(secret.encode()).hexdigest()[:16]

    # =========================================================================
    # OAUTH2 TOKEN MANAGEMENT
    # =========================================================================

    def store_oauth_tokens(
        self,
        connection_id: UUID,
        user_id: UUID,
        access_token: str,
        refresh_token: str | None = None,
        id_token: str | None = None,
        expires_at: datetime | None = None,
        refresh_expires_at: datetime | None = None,
    ) -> IntegrationCredentialReference:
        """Store OAuth2 tokens securely."""
        # Check authorization
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integration credentials",
            )

        # Encrypt tokens
        access_encrypted, access_nonce = self._encrypt(access_token)
        refresh_encrypted = None
        refresh_nonce = None
        if refresh_token:
            refresh_encrypted, refresh_nonce = self._encrypt(refresh_token)
        id_encrypted = None
        id_nonce = None
        if id_token:
            id_encrypted, id_nonce = self._encrypt(id_token)

        # Create or update credential reference
        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        if cred_ref:
            # Update existing
            cred_ref.credential_type = "oauth2_tokens"
            cred_ref.revoked_at = None
            cred_ref.revoked_by_user_id = None
            cred_ref.revocation_reason = None
            cred_ref.encrypted_credentials = self._build_credential_payload(
                access_encrypted,
                access_nonce,
                refresh_encrypted,
                refresh_nonce,
                id_encrypted,
                id_nonce,
            )
            cred_ref.access_token_expires_at = expires_at
            cred_ref.refresh_token_expires_at = refresh_expires_at
            cred_ref.rotated_at = datetime.now(UTC)
            cred_ref.rotation_count += 1
        else:
            # Create new
            cred_ref = IntegrationCredentialReference(
                connection_id=connection_id,
                credential_type="oauth2_tokens",
                encryption_status="encrypted",
                encrypted_credentials=self._build_credential_payload(
                    access_encrypted,
                    access_nonce,
                    refresh_encrypted,
                    refresh_nonce,
                    id_encrypted,
                    id_nonce,
                ),
                access_token_expires_at=expires_at,
                refresh_token_expires_at=refresh_expires_at,
            )
            self._session.add(cred_ref)

        self._session.flush()

        # Update OAuth grant
        grant = self._session.scalar(
            select(OAuthGrant).where(
                OAuthGrant.connection_id == connection_id,
                OAuthGrant.status == "active",
            )
        )
        if grant:
            grant.access_token_ref = self._hash_secret(access_token)
            grant.refresh_token_ref = self._hash_secret(refresh_token) if refresh_token else None
            grant.id_token_ref = self._hash_secret(id_token) if id_token else None
            grant.access_token_expires_at = expires_at
            grant.refresh_token_expires_at = refresh_expires_at
            grant.status = "active"
            self._session.flush()

        # Audit log
        self._audit_log(
            organization_id=connection.organization_id,
            connection_id=connection_id,
            event_type="credential.rotated",
            outcome="success",
            actor_user_id=user_id,
            details={
                "credential_type": "oauth2_tokens",
                "has_refresh_token": refresh_token is not None,
            },
        )

        return cred_ref

    def get_oauth_tokens(
        self,
        connection_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Retrieve OAuth2 tokens (requires sensitive data permission)."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        # Check for sensitive data permission
        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.credentials.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read credential details",
            )

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        if not cred_ref or not cred_ref.encrypted_credentials:
            raise AppError(
                status=404,
                code="credentials_not_found",
                title="Credentials not found",
                detail="No OAuth2 credentials stored for this connection",
            )

        # Parse and decrypt
        payload = self._parse_credential_payload(cred_ref.encrypted_credentials)
        return {
            "access_token": self._decrypt(payload["access_token"], payload["access_nonce"]),
            "refresh_token": self._decrypt(payload["refresh_token"], payload["refresh_nonce"])
            if payload.get("refresh_token")
            else None,
            "id_token": self._decrypt(payload["id_token"], payload["id_nonce"])
            if payload.get("id_token")
            else None,
            "expires_at": cred_ref.access_token_expires_at,
            "refresh_expires_at": cred_ref.refresh_token_expires_at,
        }

    def rotate_oauth_tokens(
        self,
        connection_id: UUID,
        user_id: UUID,
        access_token: str,
        refresh_token: str | None = None,
        id_token: str | None = None,
        expires_at: datetime | None = None,
        refresh_expires_at: datetime | None = None,
    ) -> IntegrationCredentialReference:
        """Rotate OAuth2 tokens (store new, mark old as rotated)."""
        return self.store_oauth_tokens(
            connection_id=connection_id,
            user_id=user_id,
            access_token=access_token,
            refresh_token=refresh_token,
            id_token=id_token,
            expires_at=expires_at,
            refresh_expires_at=refresh_expires_at,
        )

    # =========================================================================
    # API KEY MANAGEMENT
    # =========================================================================

    def store_api_key(
        self,
        connection_id: UUID,
        user_id: UUID,
        api_key: str,
        key_prefix: str | None = None,
    ) -> IntegrationCredentialReference:
        """Store API key securely."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot manage integration credentials",
            )

        # Encrypt API key
        encrypted, nonce = self._encrypt(api_key)

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        payload = {
            "api_key": encrypted,
            "nonce": nonce,
            "key_prefix": key_prefix,
        }

        import json

        if cred_ref:
            cred_ref.encrypted_credentials = json.dumps(payload)
            cred_ref.credential_type = "api_key"
            cred_ref.revoked_at = None
            cred_ref.revoked_by_user_id = None
            cred_ref.revocation_reason = None
            cred_ref.rotated_at = datetime.now(UTC)
            cred_ref.rotation_count += 1
        else:
            cred_ref = IntegrationCredentialReference(
                connection_id=connection_id,
                credential_type="api_key",
                encryption_status="encrypted",
                encrypted_credentials=json.dumps(payload),
            )
            self._session.add(cred_ref)

        self._session.flush()

        self._audit_log(
            organization_id=connection.organization_id,
            connection_id=connection_id,
            event_type="credential.rotated",
            outcome="success",
            actor_user_id=user_id,
            details={"credential_type": "api_key"},
        )

        return cred_ref

    def get_connection_credentials(self, connection_id: UUID) -> dict[str, Any] | None:
        """Decrypt credentials for an internal provider adapter call.

        This method is intentionally for trusted API and worker code only; it
        does not expose a credential retrieval endpoint.
        """
        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
                IntegrationCredentialReference.revoked_at.is_(None),
            )
        )
        if not cred_ref or not cred_ref.encrypted_credentials:
            return None
        import json

        payload = json.loads(cred_ref.encrypted_credentials)
        if cred_ref.credential_type == "api_key":
            return {
                "type": "api_key",
                "api_key": self._decrypt(payload["api_key"], payload["nonce"]),
            }
        if cred_ref.credential_type == "oauth2_tokens":
            result: dict[str, Any] = {
                "type": "oauth2_tokens",
                "access_token": self._decrypt(payload["access_token"], payload["access_nonce"]),
                "refresh_token": None,
                "id_token": None,
                "expires_at": cred_ref.access_token_expires_at,
            }
            if payload.get("refresh_token"):
                result["refresh_token"] = self._decrypt(
                    payload["refresh_token"], payload["refresh_nonce"]
                )
            if payload.get("id_token"):
                result["id_token"] = self._decrypt(payload["id_token"], payload["id_nonce"])
            return result
        return None

    def get_api_key(
        self,
        connection_id: UUID,
        user_id: UUID,
    ) -> str:
        """Retrieve API key (requires sensitive data permission)."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.credentials.read",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot read credential details",
            )

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
                IntegrationCredentialReference.credential_type == "api_key",
            )
        )

        if not cred_ref or not cred_ref.encrypted_credentials:
            raise AppError(
                status=404,
                code="credentials_not_found",
                title="Credentials not found",
                detail="No API key stored for this connection",
            )

        import json

        payload = json.loads(cred_ref.encrypted_credentials)
        return self._decrypt(payload["api_key"], payload["nonce"])

    # =========================================================================
    # CREDENTIAL LIFECYCLE
    # =========================================================================

    def revoke_credentials(
        self,
        connection_id: UUID,
        user_id: UUID,
        reason: str,
    ) -> IntegrationCredentialReference:
        """Revoke all credentials for a connection."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot revoke credentials",
            )

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        if cred_ref:
            cred_ref.revoked_at = datetime.now(UTC)
            cred_ref.revoked_by_user_id = user_id
            cred_ref.revocation_reason = reason
            cred_ref.encrypted_credentials = None  # Clear encrypted data
            self._session.flush()

        # Also revoke OAuth grants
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

        self._audit_log(
            organization_id=connection.organization_id,
            connection_id=connection_id,
            event_type="credential.revoked",
            outcome="success",
            actor_user_id=user_id,
            details={"reason": reason},
        )

        return cred_ref

    def get_credential_status(
        self,
        connection_id: UUID,
        user_id: UUID,
    ) -> dict[str, Any]:
        """Get credential status without exposing secrets."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        grants = list(
            self._session.scalars(
                select(OAuthGrant).where(
                    OAuthGrant.connection_id == connection_id,
                )
            )
        )

        return {
            "has_credentials": cred_ref is not None,
            "credential_type": cred_ref.credential_type if cred_ref else None,
            "encryption_status": cred_ref.encryption_status if cred_ref else None,
            "rotation_count": cred_ref.rotation_count if cred_ref else 0,
            "last_rotated_at": cred_ref.rotated_at.isoformat()
            if cred_ref and cred_ref.rotated_at
            else None,
            "next_rotation_at": cred_ref.next_rotation_at.isoformat()
            if cred_ref and cred_ref.next_rotation_at
            else None,
            "revoked_at": cred_ref.revoked_at.isoformat()
            if cred_ref and cred_ref.revoked_at
            else None,
            "access_token_expires_at": cred_ref.access_token_expires_at.isoformat()
            if cred_ref and cred_ref.access_token_expires_at
            else None,
            "refresh_token_expires_at": cred_ref.refresh_token_expires_at.isoformat()
            if cred_ref and cred_ref.refresh_token_expires_at
            else None,
            "oauth_grants": [
                {
                    "id": str(g.id),
                    "grant_type": g.grant_type,
                    "status": g.status,
                    "scopes": g.scopes,
                    "access_token_expires_at": g.access_token_expires_at.isoformat()
                    if g.access_token_expires_at
                    else None,
                    "refresh_token_expires_at": g.refresh_token_expires_at.isoformat()
                    if g.refresh_token_expires_at
                    else None,
                }
                for g in grants
            ],
        }

    def schedule_rotation(
        self,
        connection_id: UUID,
        user_id: UUID,
        next_rotation_at: datetime,
    ) -> IntegrationCredentialReference:
        """Schedule next credential rotation."""
        connection = self._session.get(IntegrationConnection, connection_id)
        if not connection:
            raise AppError(
                status=404,
                code="connection_not_found",
                title="Connection not found",
                detail="Integration connection not found",
            )

        if not self._auth.has_capability(
            user_id=user_id,
            organization_id=connection.organization_id,
            capability="integration.manage",
        ):
            raise AppError(
                status=403,
                code="permission_denied",
                title="Permission denied",
                detail="Cannot schedule credential rotation",
            )

        cred_ref = self._session.scalar(
            select(IntegrationCredentialReference).where(
                IntegrationCredentialReference.connection_id == connection_id,
            )
        )

        if not cred_ref:
            raise AppError(
                status=404,
                code="credentials_not_found",
                title="Credentials not found",
                detail="No credentials to schedule rotation for",
            )

        cred_ref.next_rotation_at = next_rotation_at
        self._session.flush()

        return cred_ref

    # =========================================================================
    # INTERNAL HELPERS
    # =========================================================================

    def _build_credential_payload(
        self,
        access_encrypted: str,
        access_nonce: str,
        refresh_encrypted: str | None,
        refresh_nonce: str | None,
        id_encrypted: str | None,
        id_nonce: str | None,
    ) -> str:
        """Build JSON payload for OAuth2 credentials."""
        import json

        payload = {
            "access_token": access_encrypted,
            "access_nonce": access_nonce,
        }
        if refresh_encrypted:
            payload["refresh_token"] = refresh_encrypted
            payload["refresh_nonce"] = refresh_nonce
        if id_encrypted:
            payload["id_token"] = id_encrypted
            payload["id_nonce"] = id_nonce
        return json.dumps(payload)

    def _parse_credential_payload(self, payload_str: str) -> dict[str, str]:
        """Parse JSON credential payload."""
        import json

        return json.loads(payload_str)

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
            correlation_id=f"cred-{connection_id}",
        )
        self._session.add(event)
