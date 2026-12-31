"""InvoiceTruth document storage adapter.

P06-004 — Database Migration, Seeding & Reset Infrastructure
P06-005 — Secure Upload API & Document Ingestion Service

STATUS: Implemented against the existing backend foundation.

Provides an abstract storage interface with a MinIO/S3 implementation for
development. All storage operations are server-side; credentials are never
exposed to the browser.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath


class StorageAdapter(ABC):
    """Abstract base class for document storage adapters.

    Implementations must ensure that:
    - Object keys are never derived from untrusted filenames
    - Access is restricted to authorized tenants
    - No credentials are exposed to callers
    """

    @abstractmethod
    def put_object(
        self,
        bucket: str,
        key: str,
        data: bytes,
        content_type: str,
    ) -> None:
        """Store an object in the bucket.

        Args:
            bucket: Storage bucket name
            key: Server-generated object key (not derived from filenames)
            data: File bytes
            content_type: MIME type

        Raises:
            StorageError: If the object cannot be stored
        """
        raise NotImplementedError

    @abstractmethod
    def get_object(self, bucket: str, key: str) -> bytes:
        """Retrieve an object from storage.

        Args:
            bucket: Storage bucket name
            key: Object key

        Returns:
            Object bytes

        Raises:
            StorageError: If the object cannot be retrieved
        """
        raise NotImplementedError

    @abstractmethod
    def head_object(self, bucket: str, key: str) -> dict:
        """Get object metadata without retrieving the body.

        Args:
            bucket: Storage bucket name
            key: Object key

        Returns:
            Dictionary with metadata (content_type, content_length, etc.)

        Raises:
            StorageError: If the object does not exist or cannot be read
        """
        raise NotImplementedError

    @abstractmethod
    def delete_object(self, bucket: str, key: str) -> None:
        """Delete an object from storage.

        Args:
            bucket: Storage bucket name
            key: Object key

        Raises:
            StorageError: If the object cannot be deleted
        """
        raise NotImplementedError


class StorageError(Exception):
    """Raised when storage operations fail."""

    pass


class LocalFilesystemStorageAdapter(StorageAdapter):
    """Private local-development adapter; never use this for deployed environments."""

    def __init__(self, root_directory: str) -> None:
        self._root = Path(root_directory).expanduser().resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _paths(self, bucket: str, key: str) -> tuple[Path, Path]:
        relative = PurePosixPath(key)
        safe_segment = re.compile(r"^[A-Za-z0-9._-]+$")
        if (
            not bucket
            or bucket in {".", ".."}
            or not safe_segment.fullmatch(bucket)
            or not key
            or relative.is_absolute()
            or any(part in {"", ".", ".."} for part in relative.parts)
            or any(not safe_segment.fullmatch(part) for part in relative.parts)
        ):
            raise StorageError("Invalid object path")
        base = (self._root / "objects" / bucket).resolve()
        if not base.is_relative_to(self._root):
            raise StorageError("Object bucket escapes the configured storage root")
        object_path = (base.joinpath(*relative.parts)).resolve()
        if not object_path.is_relative_to(base):
            raise StorageError("Object path escapes the configured storage root")
        metadata_bucket = (self._root / "metadata" / bucket).resolve()
        metadata_path = metadata_bucket / f"{hashlib.sha256(key.encode()).hexdigest()}.json"
        if not metadata_path.is_relative_to(self._root):
            raise StorageError("Metadata path escapes the configured storage root")
        return object_path, metadata_path

    def put_object(self, bucket: str, key: str, data: bytes, content_type: str) -> None:
        object_path, metadata_path = self._paths(bucket, key)
        try:
            object_path.parent.mkdir(parents=True, exist_ok=True)
            metadata_path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "content_type": content_type,
                "content_length": len(data),
                "etag": hashlib.sha256(data).hexdigest(),
            }
            for target, contents in (
                (object_path, data),
                (metadata_path, json.dumps(payload, separators=(",", ":")).encode()),
            ):
                fd, temporary_name = tempfile.mkstemp(prefix=".upload-", dir=target.parent)
                try:
                    with os.fdopen(fd, "wb") as temporary_file:
                        temporary_file.write(contents)
                        temporary_file.flush()
                        os.fsync(temporary_file.fileno())
                    os.replace(temporary_name, target)
                finally:
                    Path(temporary_name).unlink(missing_ok=True)
        except OSError as exc:
            raise StorageError("Failed to store local object") from exc

    def get_object(self, bucket: str, key: str) -> bytes:
        object_path, _ = self._paths(bucket, key)
        try:
            return object_path.read_bytes()
        except FileNotFoundError as exc:
            raise StorageError("Object not found") from exc
        except OSError as exc:
            raise StorageError("Failed to retrieve local object") from exc

    def head_object(self, bucket: str, key: str) -> dict:
        object_path, metadata_path = self._paths(bucket, key)
        try:
            metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
            stat = object_path.stat()
            return {
                **metadata,
                "last_modified": datetime.fromtimestamp(stat.st_mtime, UTC),
            }
        except FileNotFoundError as exc:
            raise StorageError("Object not found") from exc
        except (OSError, ValueError, TypeError) as exc:
            raise StorageError("Failed to read local object metadata") from exc

    def delete_object(self, bucket: str, key: str) -> None:
        object_path, metadata_path = self._paths(bucket, key)
        try:
            object_path.unlink(missing_ok=False)
            metadata_path.unlink(missing_ok=True)
        except FileNotFoundError as exc:
            raise StorageError("Object not found") from exc
        except OSError as exc:
            raise StorageError("Failed to delete local object") from exc


def create_storage_adapter(settings) -> StorageAdapter:
    """Build the configured local, MinIO, or S3-compatible storage adapter."""
    if settings.object_storage_backend == "filesystem":
        return LocalFilesystemStorageAdapter(settings.object_storage_local_root)
    return MinIOStorageAdapter(
        endpoint=settings.object_storage_endpoint,
        access_key=settings.object_storage_access_key,
        secret_key=settings.object_storage_secret_key,
        region=settings.object_storage_region,
        use_ssl=settings.object_storage_use_ssl,
    )


class MinIOStorageAdapter(StorageAdapter):
    """MinIO/S3-compatible storage adapter for development.

    Uses the AWS S3 API via the `boto3` library. All credentials are read
    from environment variables; no credentials are exposed to callers.
    """

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        region: str = "us-east-1",
        use_ssl: bool = False,
    ) -> None:
        """Initialize the MinIO adapter.

        Args:
            endpoint: Object storage endpoint URL
            access_key: Access key ID
            secret_key: Secret access key
            region: AWS region
            use_ssl: Whether to use HTTPS
        """
        import boto3
        from botocore.client import Config

        self._endpoint = endpoint
        self._access_key = access_key
        self._secret_key = secret_key
        self._region = region
        self._use_ssl = use_ssl

        self._client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            aws_access_key_id=access_key,
            aws_secret_access_key=secret_key,
            region_name=region,
            use_ssl=use_ssl,
            config=Config(
                retries={"max_attempts": 3, "mode": "standard"},
                connect_timeout=10,
                read_timeout=30,
                # Neon Object Storage requires path-style S3 requests. This
                # mode also works with MinIO and ordinary S3 endpoints.
                s3={"addressing_style": "path"},
            ),
        )

    def put_object(
        self,
        bucket: str,
        key: str,
        data: bytes,
        content_type: str,
    ) -> None:
        """Store an object in MinIO/S3.

        Args:
            bucket: Storage bucket name
            key: Server-generated object key
            data: File bytes
            content_type: MIME type

        Raises:
            StorageError: If the object cannot be stored
        """
        try:
            self._client.put_object(
                Bucket=bucket,
                Key=key,
                Body=data,
                ContentType=content_type,
            )
        except Exception as exc:
            raise StorageError(f"Failed to store object: {exc}") from exc

    def get_object(self, bucket: str, key: str) -> bytes:
        """Retrieve an object from storage.

        Args:
            bucket: Storage bucket name
            key: Object key

        Returns:
            Object bytes

        Raises:
            StorageError: If the object cannot be retrieved
        """
        try:
            response = self._client.get_object(Bucket=bucket, Key=key)
            return response["Body"].read()
        except self._client.exceptions.NoSuchKey as exc:
            raise StorageError(f"Object not found: {key}") from exc
        except Exception as exc:
            raise StorageError(f"Failed to retrieve object: {exc}") from exc

    def head_object(self, bucket: str, key: str) -> dict:
        """Get object metadata without retrieving the body.

        Args:
            bucket: Storage bucket name
            key: Object key

        Returns:
            Dictionary with metadata (content_type, content_length, etc.)

        Raises:
            StorageError: If the object does not exist or cannot be read
        """
        try:
            response = self._client.head_object(Bucket=bucket, Key=key)
            return {
                "content_type": response.get("ContentType"),
                "content_length": response.get("ContentLength"),
                "last_modified": response.get("LastModified"),
                "etag": response.get("ETag"),
            }
        except self._client.exceptions.NoSuchKey as exc:
            raise StorageError(f"Object not found: {key}") from exc
        except Exception as exc:
            raise StorageError(f"Failed to get object metadata: {exc}") from exc

    def delete_object(self, bucket: str, key: str) -> None:
        """Delete an object from storage.

        Args:
            bucket: Storage bucket name
            key: Object key

        Raises:
            StorageError: If the object cannot be deleted
        """
        try:
            self._client.delete_object(Bucket=bucket, Key=key)
        except Exception as exc:
            raise StorageError(f"Failed to delete object: {exc}") from exc

    def bucket_exists(self, bucket: str) -> bool:
        """Check if a bucket exists.

        Args:
            bucket: Bucket name

        Returns:
            True if the bucket exists, False otherwise
        """
        try:
            self._client.head_bucket(Bucket=bucket)
            return True
        except self._client.exceptions.NoSuchBucket:
            return False
        except Exception:
            return False
