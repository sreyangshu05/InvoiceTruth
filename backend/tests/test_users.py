"""User identity tests.

P04-002 â€” Identity Database Schema & User Entity Implementation

STATUS: Implemented against the existing backend foundation.

Covers:
- UserCreate / UserUpdate / UserResponse / AccountStatusTransition schema validation
- UserRepository.reject_protected_fields enforcement
- User API routes (integration; skipped without PostgreSQL)
"""

from __future__ import annotations

from unittest.mock import Mock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from invoicetruth.api.app import create_app
from invoicetruth.core.config import get_settings
from invoicetruth.db.user_repository import UserRepository
from invoicetruth.identity.schemas import (
    AccountStatusTransition,
    UserCreate,
    UserResponse,
    UserUpdate,
)

# ------------------------------------------------------------------
# Schema validation tests
# ------------------------------------------------------------------


def test_user_create_valid_email_normalization() -> None:
    user = UserCreate(email="  User@Example.COM ")
    assert user.email == "user@example.com"


def test_user_create_rejects_client_supplied_external_identity() -> None:
    with pytest.raises(ValidationError):
        UserCreate(email="a@b.com", external_identity_issuer="https://x.com")
    with pytest.raises(ValidationError):
        UserCreate(email="a@b.com", external_identity_subject="sub-123")


def test_user_create_rejects_invalid_email() -> None:
    with pytest.raises(ValidationError):
        UserCreate(email="not-an-email")


def test_user_create_no_external_identity_is_valid() -> None:
    user = UserCreate(email="a@b.com")
    assert user.email == "a@b.com"


def test_email_lookup_returns_all_matching_contacts_not_one_identity() -> None:
    user_a, user_b = object(), object()
    session = Mock()
    session.execute.return_value.scalars.return_value.all.return_value = [user_a, user_b]

    matches = UserRepository(session).get_by_email("shared@example.com")

    assert matches == [user_a, user_b]


def test_user_update_email_normalization() -> None:
    update = UserUpdate(email="  NEW@Example.COM ")
    assert update.email == "new@example.com"


def test_user_update_empty_is_valid() -> None:
    update = UserUpdate()
    assert update.email is None


def test_user_response_valid() -> None:
    response = UserResponse(
        id=uuid4(),
        email="user@example.com",
        account_status="active",
        verification_state="verified",
        created_at="2026-12-02T00:00:00+00:00",
        updated_at="2026-12-02T00:00:00+00:00",
        last_login_at=None,
    )
    assert response.account_status == "active"
    assert response.verification_state == "verified"


def test_account_status_transition_valid() -> None:
    transition = AccountStatusTransition(
        from_status="active",
        to_status="suspended",
        reason="Security review",
    )
    assert transition.from_status == "active"
    assert transition.to_status == "suspended"
    assert transition.reason == "Security review"


def test_account_status_transition_rejects_invalid_status() -> None:
    with pytest.raises(ValidationError):
        AccountStatusTransition(
            from_status="active",
            to_status="invalid_status",
            reason="test",
        )


def test_account_status_transition_rejects_no_op() -> None:
    with pytest.raises(ValidationError):
        AccountStatusTransition(
            from_status="active",
            to_status="active",
            reason="test",
        )


# ------------------------------------------------------------------
# Repository protected-field enforcement tests
# ------------------------------------------------------------------


def test_reject_protected_fields_allows_public_fields() -> None:
    UserRepository.reject_protected_fields({"email": "new@test.com"})


def test_reject_protected_fields_rejects_id() -> None:
    with pytest.raises(ValueError, match="id"):
        UserRepository.reject_protected_fields({"id": str(uuid4())})


def test_reject_protected_fields_rejects_timestamps() -> None:
    with pytest.raises(ValueError, match="created_at"):
        UserRepository.reject_protected_fields({"created_at": "2026-01-01"})
    with pytest.raises(ValueError, match="updated_at"):
        UserRepository.reject_protected_fields({"updated_at": "2026-01-01"})
    with pytest.raises(ValueError, match="last_login_at"):
        UserRepository.reject_protected_fields({"last_login_at": "2026-01-01"})


def test_reject_protected_fields_rejects_external_identity() -> None:
    with pytest.raises(ValueError, match="external_identity_issuer"):
        UserRepository.reject_protected_fields({"external_identity_issuer": "https://x.com"})
    with pytest.raises(ValueError, match="external_identity_subject"):
        UserRepository.reject_protected_fields({"external_identity_subject": "sub-123"})


def test_reject_protected_fields_rejects_soft_delete() -> None:
    with pytest.raises(ValueError, match="is_deleted"):
        UserRepository.reject_protected_fields({"is_deleted": True})
    with pytest.raises(ValueError, match="deleted_at"):
        UserRepository.reject_protected_fields({"deleted_at": "2026-01-01"})


# ------------------------------------------------------------------
# Integration tests (require PostgreSQL)
# ------------------------------------------------------------------


@pytest.fixture()
def client() -> TestClient:
    """Create a route client without starting unrelated provider lifecycles."""
    app = create_app()
    app.state.settings = get_settings().model_copy(
        update={
            "oidc_issuer": "",
            "oidc_client_id": "",
            "oidc_recovery_url": "",
            "oidc_mfa_url": "",
        }
    )
    return TestClient(app)


@pytest.mark.integration
def test_users_router_is_registered() -> None:
    """Integration test marker â€” verifies the users router is importable.

    Full route integration requires a running PostgreSQL database and is
    exercised in CI with the postgres service container.
    """
    from invoicetruth.api.routes.users import router

    assert router is not None
    assert router.prefix == "/api/v1/users"


def test_public_registration_is_disabled_until_oidc_is_configured(
    client: TestClient,
) -> None:
    response = client.post("/api/v1/users", json={"email": "person@example.com"})

    assert response.status_code == 503
    assert response.json()["code"] == "registration_not_configured"


def test_public_registration_rejects_client_supplied_oidc_identity(
    client: TestClient,
) -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "email": "person@example.com",
            "external_identity_issuer": "https://issuer.example",
            "external_identity_subject": "victim-subject",
        },
    )

    assert response.status_code == 422


def test_administrative_user_lookup_requires_authentication(client: TestClient) -> None:
    response = client.get(f"/api/v1/users/{uuid4()}")

    assert response.status_code == 401


def test_registration_entry_uses_oidc_and_provider_portal_routes_fail_closed(
    client: TestClient,
) -> None:
    registration = client.get("/api/v1/auth/register", follow_redirects=False)
    assert registration.status_code == 307
    assert registration.headers["location"] == "/api/v1/auth/oidc/login"

    recovery = client.get("/api/v1/auth/recovery")
    assert recovery.status_code == 503
    assert recovery.json()["code"] == "recovery_not_configured"

    mfa = client.get("/api/v1/auth/mfa")
    assert mfa.status_code == 503
    assert mfa.json()["code"] == "mfa_not_configured"


def test_provider_portal_redirects_use_operator_configured_urls(client: TestClient) -> None:
    settings = client.app.state.settings
    settings.oidc_recovery_url = "https://identity.example.test/recover"
    settings.oidc_mfa_url = "https://identity.example.test/security/mfa"

    recovery = client.get("/api/v1/auth/recovery", follow_redirects=False)
    assert recovery.status_code == 303
    assert recovery.headers["location"] == settings.oidc_recovery_url

    mfa = client.get("/api/v1/auth/mfa", follow_redirects=False)
    assert mfa.status_code == 303
    assert mfa.headers["location"] == settings.oidc_mfa_url
