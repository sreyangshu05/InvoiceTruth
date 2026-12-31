from __future__ import annotations

from invoicetruth.core.redaction import REDACTED, redact_mapping


def test_redacts_secrets() -> None:
    result = redact_mapping(
        {
            "password": "hunter2",
            "message": "ok",
            "authorization": "Bearer abc.def",
        }
    )
    assert result["password"] == REDACTED
    assert result["authorization"] == REDACTED
    assert result["message"] == "ok"
