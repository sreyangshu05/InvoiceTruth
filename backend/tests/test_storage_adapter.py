from __future__ import annotations

from pathlib import Path

import pytest

from invoicetruth.storage.adapter import LocalFilesystemStorageAdapter, StorageError


def test_local_filesystem_storage_round_trip_and_metadata(tmp_path: Path) -> None:
    adapter = LocalFilesystemStorageAdapter(str(tmp_path / "objects"))
    payload = b"private synthetic invoice"

    adapter.put_object("test-bucket", "tenant/0f4a/document.pdf", payload, "application/pdf")

    assert adapter.get_object("test-bucket", "tenant/0f4a/document.pdf") == payload
    metadata = adapter.head_object("test-bucket", "tenant/0f4a/document.pdf")
    assert metadata["content_type"] == "application/pdf"
    assert metadata["content_length"] == len(payload)
    assert metadata["etag"]
    assert metadata["last_modified"] is not None

    adapter.delete_object("test-bucket", "tenant/0f4a/document.pdf")
    with pytest.raises(StorageError, match="Object not found"):
        adapter.get_object("test-bucket", "tenant/0f4a/document.pdf")


@pytest.mark.parametrize("key", ["../escape", "tenant/../../escape", r"tenant\\escape"])
def test_local_filesystem_storage_rejects_traversal(tmp_path: Path, key: str) -> None:
    adapter = LocalFilesystemStorageAdapter(str(tmp_path / "objects"))

    with pytest.raises(StorageError, match="Invalid object path"):
        adapter.put_object("test-bucket", key, b"no", "text/plain")
