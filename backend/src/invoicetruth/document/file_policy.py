"""File policy configuration.

P06-006 — File Validation, Content-Type Verification & Upload Security

STATUS: Implemented against the existing backend foundation.

Centralizes all file-related policy configuration: allowed file extensions,
MIME types, maximum file sizes, and other upload-related policies.

These values define the boundaries of what InvoiceTruth will accept for
document uploads. All values are security-relevant and should only be
changed through an approved change process.
"""

from invoicetruth.document.validation import (
    ALLOWED_EXTENSIONS,
    MAX_FILE_SIZE_BYTES,
    MIME_SIGNATURES,
)

__all__ = [
    "ALLOWED_EXTENSIONS",
    "MAX_FILE_SIZE_BYTES",
    "MIME_SIGNATURES",
]

# Maximum file size in bytes (10 MB).
MAX_FILE_SIZE_BYTES: int = MAX_FILE_SIZE_BYTES

# Maximum file size in megabytes (for display/logging purposes).
MAX_FILE_SIZE_MB: float = MAX_FILE_SIZE_BYTES / (1024 * 1024)

# Approved file extensions (lowercase, including leading dot).
ALLOWED_EXTENSIONS: frozenset[str] = ALLOWED_EXTENSIONS

# MIME type to magic byte signatures mapping.
MIME_SIGNATURES: dict[str, list[bytes]] = MIME_SIGNATURES

# Supported MIME types (keys of MIME_SIGNATURES).
SUPPORTED_MIME_TYPES: frozenset[str] = frozenset(MIME_SIGNATURES.keys())
