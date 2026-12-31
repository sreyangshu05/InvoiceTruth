"""File validation service.

P06-006 — File Validation, Content-Type Verification & Upload Security

STATUS: Implemented against the existing backend foundation.

Provides server-side file validation including:

- File extension validation against an approved allowlist
- Declared MIME type verification against magic byte signatures
- File signature (magic byte) detection
- File size limit enforcement
- Suspicious file detection

No application-managed passwords are stored. All validation is performed
server-side; client-supplied values are never trusted for security decisions.
"""

from __future__ import annotations

from invoicetruth.core.errors import AppError

# File types currently implemented end-to-end by the ingestion validator.
# Additional types remain disabled until parser and scanner support is reviewed.
ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".jpg",
        ".jpeg",
        ".png",
        ".tif",
        ".tiff",
    }
)

# Maximum file size in bytes (10 MB).
MAX_FILE_SIZE_BYTES: int = 10 * 1024 * 1024

# Signature allowlist for formats currently supported by the upload service.
MIME_SIGNATURES: dict[str, list[bytes]] = {
    "application/pdf": [b"%PDF"],
    "image/jpeg": [b"\xff\xd8\xff"],
    "image/png": [b"\x89PNG\r\n\x1a\n"],
    "image/tiff": [b"II*\x00", b"MM\x00*"],
}

EXTENSION_CONTENT_TYPES: dict[str, frozenset[str]] = {
    ".pdf": frozenset({"application/pdf"}),
    ".jpg": frozenset({"image/jpeg"}),
    ".jpeg": frozenset({"image/jpeg"}),
    ".png": frozenset({"image/png"}),
    ".tif": frozenset({"image/tiff"}),
    ".tiff": frozenset({"image/tiff"}),
}


def validate_extension_content_type(filename: str, content_type: str) -> str:
    """Require the extension and declared MIME type to describe the same format."""
    extension = validate_file_extension(filename)
    normalized_type = content_type.lower().strip()
    if normalized_type not in EXTENSION_CONTENT_TYPES[extension]:
        raise FileValidationError(
            code="file_extension_mismatch",
            title="File type mismatch",
            detail="The filename extension does not match the declared content type.",
            status=415,
        )
    return extension


class FileValidationError(AppError):
    """Raised when a file fails validation checks."""

    def __init__(
        self,
        *,
        code: str,
        title: str,
        detail: str,
        status: int = 400,
    ) -> None:
        super().__init__(status=status, code=code, title=title, detail=detail)


def validate_file_extension(filename: str) -> str:
    """Validate file extension against the approved allowlist.

    Args:
        filename: The original filename as submitted by the client.

    Returns:
        The lowercased file extension (including the leading dot).

    Raises:
        FileValidationError: If the extension is missing or not in the
            approved allowlist, or if path traversal sequences are detected.
    """
    if not filename or "." not in filename:
        raise FileValidationError(
            code="invalid_filename",
            title="Invalid filename",
            detail="Filename must include a file extension.",
        )

    # Check for path traversal attempts
    if ".." in filename or "/" in filename or "\\" in filename or "\0" in filename:
        raise FileValidationError(
            code="path_traversal_detected",
            title="Path traversal detected",
            detail="Filename must not contain path traversal sequences.",
        )

    extension = filename.rsplit(".", 1)[-1].lower()
    extension_with_dot = f".{extension}"

    if extension_with_dot not in ALLOWED_EXTENSIONS:
        raise FileValidationError(
            code="unsupported_file_type",
            title="Unsupported file type",
            detail=f"File extension '.{extension}' is not supported.",
        )

    return extension_with_dot


def validate_file_size(file_size_bytes: int) -> None:
    """Validate file size against the maximum allowed limit.

    Args:
        file_size_bytes: The size of the file in bytes.

    Raises:
        FileValidationError: If the file size exceeds the maximum allowed
            limit or is zero.
    """
    if file_size_bytes <= 0:
        raise FileValidationError(
            code="empty_file",
            title="Empty file",
            detail="The uploaded file is empty.",
            status=400,
        )

    if file_size_bytes > MAX_FILE_SIZE_BYTES:
        max_mb = MAX_FILE_SIZE_BYTES / (1024 * 1024)
        file_mb = file_size_bytes / (1024 * 1024)
        raise FileValidationError(
            code="file_too_large",
            title="File too large",
            detail=(f"File size {file_mb:.1f} MB exceeds maximum {max_mb:.1f} MB."),
            status=413,
        )


def validate_file_signature(file_data: bytes, content_type: str) -> str:
    """Validate file content against declared MIME type using magic bytes.

    Performs magic byte detection to verify that the file content matches
    the declared MIME type. This prevents file type spoofing attacks where
    a malicious file is renamed with an allowed extension.

    Args:
        file_data: The raw file bytes.
        content_type: The client-declared MIME type.

    Returns:
        The detected MIME type if validation succeeds.

    Raises:
        FileValidationError: If the file type is unsupported or the file
            content does not match the declared type.
    """
    content_type_lower = content_type.lower().strip()

    if content_type_lower not in MIME_SIGNATURES:
        raise FileValidationError(
            code="unsupported_file_type",
            title="Unsupported file type",
            detail=f"File type '{content_type}' is not supported.",
            status=415,
        )

    expected_signatures = MIME_SIGNATURES[content_type_lower]

    # Some types (like text/plain) have no magic bytes and are validated
    # by extension only.
    if not expected_signatures:
        return content_type_lower

    if not any(file_data.startswith(sig) for sig in expected_signatures):
        raise FileValidationError(
            code="file_type_mismatch",
            title="File type mismatch",
            detail=(f"The file content does not match the declared type '{content_type}'."),
            status=415,
        )

    return content_type_lower


def validate_checksum(checksum: str) -> str:
    """Validate SHA-256 checksum format.

    Args:
        checksum: The checksum string to validate.

    Returns:
        The validated, lowercased checksum string.

    Raises:
        FileValidationError: If the checksum is not a valid 64-character hex string.
    """
    v = checksum.strip().lower()
    if len(v) != 64:
        raise FileValidationError(
            code="invalid_checksum",
            title="Invalid checksum",
            detail="Checksum must be a 64-character hex string.",
        )
    try:
        int(v, 16)
    except ValueError:
        raise FileValidationError(
            code="invalid_checksum",
            title="Invalid checksum",
            detail="Checksum must be a valid hex string.",
        ) from None
    return v


def validate_file(
    filename: str,
    content_type: str,
    file_size_bytes: int,
    file_data: bytes,
) -> str:
    """Perform complete file validation.

    Validates filename, file size, content type, and file signature
    (magic bytes). Returns the validated, normalized MIME type.

    Args:
        filename: The original filename as submitted by the client.
        content_type: The client-declared MIME type.
        file_size_bytes: File size in bytes.
        file_data: Raw file bytes.

    Returns:
        The validated, normalized MIME type.

    Raises:
        FileValidationError: If any validation check fails.
    """
    validate_extension_content_type(filename, content_type)

    # Validate file size
    validate_file_size(file_size_bytes)

    # Validate content type and file signature
    validated_content_type = validate_file_signature(file_data, content_type)

    return validated_content_type


def get_allowed_extensions() -> frozenset[str]:
    """Return the set of allowed file extensions."""
    return ALLOWED_EXTENSIONS


def get_max_file_size() -> int:
    """Return the maximum allowed file size in bytes."""
    return MAX_FILE_SIZE_BYTES


def get_supported_mime_types() -> frozenset[str]:
    """Return the set of supported MIME types."""
    return frozenset(MIME_SIGNATURES.keys())
