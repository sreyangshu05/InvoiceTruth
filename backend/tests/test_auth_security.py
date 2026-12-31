from __future__ import annotations

from invoicetruth.api.routes.auth import _safe_local_path, _satisfies_mfa_assurance


def test_oidc_mfa_assurance_requires_a_configured_provider_method() -> None:
    required = frozenset({"mfa", "hwk"})
    assert _satisfies_mfa_assurance({"amr": ["pwd", "mfa"]}, required)
    assert not _satisfies_mfa_assurance({"amr": ["pwd"]}, required)
    assert not _satisfies_mfa_assurance({"amr": "mfa"}, required)
    assert not _satisfies_mfa_assurance(None, required)


def test_oidc_return_path_rejects_external_and_malformed_targets() -> None:
    assert _safe_local_path("/invitations/accept") == "/invitations/accept"
    assert _safe_local_path("//attacker.example/path") == "/"
    assert _safe_local_path("https://attacker.example/") == "/"
    assert _safe_local_path("/\\\\attacker.example") == "/"
    assert _safe_local_path(None) == "/"
