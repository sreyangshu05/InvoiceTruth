"""Document lifecycle validation tests.

P06-002 — Document Lifecycle, Status Model & Business Rules

STATUS: Implemented against the existing backend foundation.

Tests cover:

- Valid lifecycle status transitions
- Invalid lifecycle status transitions (negative scenarios)
- Protected identity fields are rejected
- Processing status transitions
- Review status transitions
- Transition ownership enforcement
- Account status transitions (existing user model)
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from invoicetruth.db.user_repository import UserRepository
from invoicetruth.document.lifecycle import (
    LIFECYCLE_STATUSES,
    PROCESSING_STATUSES,
    REVIEW_STATUSES,
    TRANSITION_OWNERSHIP,
    VALID_TRANSITIONS,
    DocumentLifecycleError,
    get_valid_transitions,
    is_transition_allowed,
    validate_processing_status,
    validate_review_status,
    validate_transition,
)
from invoicetruth.identity.schemas import AccountStatusTransition

# ------------------------------------------------------------------
# User account status transition tests (existing model)
# ------------------------------------------------------------------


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
# Lifecycle status validation tests
# ------------------------------------------------------------------


def test_valid_transitions() -> None:
    assert VALID_TRANSITIONS["pending_upload"] == frozenset({"uploading", "upload_failed"})
    assert VALID_TRANSITIONS["uploading"] == frozenset({"uploaded", "upload_failed"})
    assert VALID_TRANSITIONS["uploaded"] == frozenset({"processing", "ready"})
    assert VALID_TRANSITIONS["processing"] == frozenset({"ready", "processing_failed"})
    assert VALID_TRANSITIONS["processing_failed"] == frozenset({"processing", "ready"})
    assert VALID_TRANSITIONS["ready"] == frozenset({"archived", "deleted"})
    assert VALID_TRANSITIONS["archived"] == frozenset({"deleted"})
    assert VALID_TRANSITIONS["deleted"] == frozenset()


def test_validate_transition_valid() -> None:
    validate_transition("pending_upload", "uploading", set())
    validate_transition("uploading", "uploaded", set())
    validate_transition("uploaded", "processing", {"document.upload"})
    validate_transition("uploaded", "ready", {"document.upload"})
    validate_transition("processing", "ready", set())
    validate_transition("processing_failed", "processing", {"document.manage"})
    validate_transition("processing_failed", "ready", {"document.manage"})
    validate_transition("ready", "archived", {"document.manage"})
    validate_transition("ready", "deleted", {"document.manage"})
    validate_transition("archived", "deleted", {"document.manage"})


def test_validate_transition_invalid() -> None:
    # Invalid status
    with pytest.raises(DocumentLifecycleError):
        validate_transition("invalid_status", "uploaded", set())

    with pytest.raises(DocumentLifecycleError):
        validate_transition("uploaded", "invalid_status", set())

    # Invalid transition: pending_upload -> ready (skip steps)
    with pytest.raises(DocumentLifecycleError):
        validate_transition("pending_upload", "ready", set())

    # Invalid transition: deleted -> anything
    with pytest.raises(DocumentLifecycleError):
        validate_transition("deleted", "archived", set())

    # Invalid transition: archived -> uploading
    with pytest.raises(DocumentLifecycleError):
        validate_transition("archived", "uploading", set())

    # Invalid transition: processing_failed -> uploaded (regress)
    with pytest.raises(DocumentLifecycleError):
        validate_transition("processing_failed", "uploaded", set())

    # Invalid transition: ready -> uploading (re-upload without versioning)
    with pytest.raises(DocumentLifecycleError):
        validate_transition("ready", "uploading", set())


def test_validate_transition_missing_permission() -> None:
    # upload_failed -> uploading requires document.upload
    with pytest.raises(DocumentLifecycleError):
        validate_transition("upload_failed", "uploading", set())

    # ready -> archived requires document.manage
    with pytest.raises(DocumentLifecycleError):
        validate_transition("ready", "archived", set())

    # processing_failed -> ready requires document.manage
    with pytest.raises(DocumentLifecycleError):
        validate_transition("processing_failed", "ready", set())


def test_validate_transition_with_permission() -> None:
    # upload_failed -> uploading with document.upload permission
    validate_transition("upload_failed", "uploading", {"document.upload"})

    # ready -> archived with document.manage permission
    validate_transition("ready", "archived", {"document.manage"})

    # processing_failed -> ready with document.manage permission
    validate_transition("processing_failed", "ready", {"document.manage"})


def test_get_valid_transitions() -> None:
    assert get_valid_transitions("pending_upload") == frozenset({"uploading", "upload_failed"})
    assert get_valid_transitions("deleted") == frozenset()
    assert get_valid_transitions("nonexistent") == frozenset()


def test_is_transition_allowed() -> None:
    assert is_transition_allowed("pending_upload", "uploading", set()) is True
    assert is_transition_allowed("pending_upload", "uploaded", set()) is False
    assert is_transition_allowed("deleted", "archived", set()) is False
    assert is_transition_allowed("upload_failed", "uploading", {"document.upload"}) is True
    assert is_transition_allowed("upload_failed", "uploading", set()) is False


# ------------------------------------------------------------------
# Processing status validation tests
# ------------------------------------------------------------------


def test_validate_processing_status_valid() -> None:
    validate_processing_status("pending", "processing")
    validate_processing_status("processing", "completed")
    validate_processing_status("processing", "failed")
    validate_processing_status("failed", "processing")


def test_validate_processing_status_invalid() -> None:
    with pytest.raises(DocumentLifecycleError):
        validate_processing_status("completed", "processing")

    with pytest.raises(DocumentLifecycleError):
        validate_processing_status("completed", "failed")

    with pytest.raises(DocumentLifecycleError):
        validate_processing_status("pending", "completed")


# ------------------------------------------------------------------
# Review status validation tests
# ------------------------------------------------------------------


def test_validate_review_status_valid() -> None:
    validate_review_status("unreviewed", "in_review")
    validate_review_status("in_review", "reviewed")
    validate_review_status("in_review", "unreviewed")
    validate_review_status("unreviewed", "review_required")
    validate_review_status("review_required", "in_review")
    validate_review_status("review_required", "reviewed")
    validate_review_status("reviewed", "unreviewed")


def test_validate_review_status_invalid() -> None:
    with pytest.raises(DocumentLifecycleError):
        validate_review_status("reviewed", "in_review")

    with pytest.raises(DocumentLifecycleError):
        validate_review_status("unreviewed", "reviewed")

    with pytest.raises(DocumentLifecycleError):
        validate_review_status("review_required", "unreviewed")


# ------------------------------------------------------------------
# Repository protected-field enforcement tests
# ------------------------------------------------------------------


def test_reject_protected_fields_allows_public_fields() -> None:
    UserRepository.reject_protected_fields({"email": "new@test.com"})


def test_reject_protected_fields_rejects_id() -> None:
    with pytest.raises(ValueError, match="id"):
        UserRepository.reject_protected_fields({"id": "some-id"})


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
# Transition ownership tests
# ------------------------------------------------------------------


def test_transition_ownership_mapping() -> None:
    # System-managed transitions (no permission required)
    assert TRANSITION_OWNERSHIP[("pending_upload", "uploading")] is None
    assert TRANSITION_OWNERSHIP[("uploading", "uploaded")] is None
    assert TRANSITION_OWNERSHIP[("processing", "ready")] is None

    # User-managed transitions (permission required)
    assert TRANSITION_OWNERSHIP[("upload_failed", "uploading")] == "document.upload"
    assert TRANSITION_OWNERSHIP[("ready", "archived")] == "document.manage"
    assert TRANSITION_OWNERSHIP[("ready", "deleted")] == "document.manage"
    assert TRANSITION_OWNERSHIP[("processing_failed", "ready")] == "document.manage"


def test_lifecycle_statuses_complete() -> None:
    expected = frozenset(
        {
            "pending_upload",
            "uploading",
            "uploaded",
            "upload_failed",
            "processing",
            "processing_failed",
            "ready",
            "archived",
            "deleted",
        }
    )
    assert LIFECYCLE_STATUSES == expected


def test_processing_statuses_complete() -> None:
    expected = frozenset({"pending", "processing", "completed", "failed"})
    assert PROCESSING_STATUSES == expected


def test_review_statuses_complete() -> None:
    expected = frozenset({"unreviewed", "in_review", "reviewed", "review_required"})
    assert REVIEW_STATUSES == expected
