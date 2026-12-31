"""TruthOCR security package.

P07-026 — TruthOCR Tenant Isolation, Privacy & Security Hardening

Public exports for security hardening components.
"""

from __future__ import annotations

from invoicetruth.truthocr.security.hardening import (
    ArtifactAccessController,
    CredentialManager,
    DocumentAccessResult,
    MalformedDocumentHandler,
    PromptInjectionGuard,
    ResourceLimiter,
    ResourceLimits,
    SecureDocumentRetriever,
    SecureLogger,
    TenantIsolationVerifier,
    create_artifact_access_controller,
    create_credential_manager,
    create_resource_limiter,
    create_secure_document_retriever,
    create_tenant_isolation_verifier,
)

__all__ = [
    "SecureLogger",
    "SecureDocumentRetriever",
    "TenantIsolationVerifier",
    "PromptInjectionGuard",
    "ResourceLimiter",
    "CredentialManager",
    "ArtifactAccessController",
    "MalformedDocumentHandler",
    "ResourceLimits",
    "DocumentAccessResult",
    "SecureLogger",
    "create_secure_document_retriever",
    "create_resource_limiter",
    "create_credential_manager",
    "create_artifact_access_controller",
    "create_tenant_isolation_verifier",
]
