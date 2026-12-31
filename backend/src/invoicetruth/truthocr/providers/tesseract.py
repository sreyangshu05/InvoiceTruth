"""Local Tesseract OCR adapter for development and test environments."""

from __future__ import annotations

import asyncio
import io
import re
import subprocess
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import UUID

from invoicetruth.truthocr.providers.base import (
    OCRPageResult,
    OCRProvider,
    OCRResult,
    ProviderCapability,
    ProviderConfigurationError,
    ProviderError,
    ProviderHealth,
    ProviderTimeoutError,
)

_SUPPORTED_TYPES = {
    "application/pdf": "pdf",
    "image/jpeg": "jpeg",
    "image/png": "png",
    "image/tiff": "tiff",
}
_MAX_PIXELS_PER_PAGE = 36_000_000
_MAX_DOCUMENT_BYTES = 50 * 1024 * 1024


class TesseractOCRProvider(OCRProvider):
    """Run a local Tesseract executable on bounded PDF/image pages.

    PDF rendering uses PDFium; image decoding uses Pillow. Each rasterized
    page is written to the configured local temporary directory, processed
    without a shell, then removed before returning.
    """

    def __init__(
        self,
        *,
        executable: str,
        temp_directory: str,
        language: str = "eng",
        dpi: int = 300,
        max_pages: int = 100,
        timeout_seconds: int = 120,
    ) -> None:
        self._executable = executable
        self._temp_directory = Path(temp_directory)
        self._language = language
        self._dpi = dpi
        self._max_pages = max_pages
        self._timeout_seconds = timeout_seconds
        if not self._temp_directory.is_dir():
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initialize",
                details={"reason": "configured temporary directory is unavailable"},
            )
        if not Path(executable).is_file():
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initialize",
                details={"reason": "configured Tesseract executable is unavailable"},
            )
        if not re.fullmatch(r"[A-Za-z0-9_]+(?:\+[A-Za-z0-9_]+)*", language):
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="initialize",
                details={"reason": "language must be a Tesseract language code or '+' list"},
            )

    @property
    def provider_name(self) -> str:
        return "tesseract"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name=self.provider_name,
            stage="ocr",
            supported_formats=frozenset(_SUPPORTED_TYPES),
            max_file_size_bytes=_MAX_DOCUMENT_BYTES,
            max_pages=self._max_pages,
            supported_languages=frozenset(self._language.split("+")),
            provides_bounding_boxes=False,
            provides_confidence=False,
            provides_layout_analysis=False,
            estimated_cost_per_page="0",
            cost_currency="USD",
        )

    async def extract_text(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> OCRResult:
        del correlation_id  # Identity is retained in the caller's job/audit context.
        if not document_bytes or len(document_bytes) > _MAX_DOCUMENT_BYTES:
            raise ProviderError(
                "Document size is outside local OCR limits",
                provider=self.provider_name,
                operation="extract_text",
                error_class="InputLimitExceeded",
            )
        if content_type not in _SUPPORTED_TYPES:
            raise ProviderError(
                "Document format is not supported by local OCR",
                provider=self.provider_name,
                operation="extract_text",
                error_class="UnsupportedFormat",
            )

        try:
            import pypdfium2 as pdfium
            from PIL import Image
        except ImportError as exc:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="extract_text",
                details={"reason": "PDF/image rendering dependencies are not installed"},
            ) from exc

        started = time.monotonic()
        language = str((options or {}).get("language", self._language))
        document = None
        try:
            if content_type == "application/pdf":
                try:
                    document = pdfium.PdfDocument(document_bytes)
                except Exception as exc:
                    raise ProviderError(
                        "Document decoding failed",
                        provider=self.provider_name,
                        operation="decode_document",
                        error_class="InvalidDocument",
                    ) from exc
                page_count = len(document)
            else:
                try:
                    with Image.open(io.BytesIO(document_bytes)) as image:
                        image.verify()
                    with Image.open(io.BytesIO(document_bytes)) as image:
                        width, height = image.size
                        if width <= 0 or height <= 0 or width * height > _MAX_PIXELS_PER_PAGE:
                            raise ProviderError(
                                "Image dimensions exceed local OCR limits",
                                provider=self.provider_name,
                                operation="decode_document",
                                error_class="PixelLimitExceeded",
                                details={"max_pixels": _MAX_PIXELS_PER_PAGE},
                            )
                        page_count = getattr(image, "n_frames", 1)
                        if page_count < 1 or page_count > self._max_pages:
                            raise ProviderError(
                                "Document page count is outside local OCR limits",
                                provider=self.provider_name,
                                operation="decode_document",
                                error_class="PageLimitExceeded",
                                details={"max_pages": self._max_pages},
                            )
                        image_format = image.format
                        if image_format not in {"JPEG", "PNG", "TIFF"}:
                            raise ValueError("unsupported image format")
                        images = []
                        for frame in range(page_count):
                            image.seek(frame)
                            width, height = image.size
                            if width <= 0 or height <= 0 or width * height > _MAX_PIXELS_PER_PAGE:
                                raise ProviderError(
                                    "Image dimensions exceed local OCR limits",
                                    provider=self.provider_name,
                                    operation="decode_document",
                                    error_class="PixelLimitExceeded",
                                    details={"max_pixels": _MAX_PIXELS_PER_PAGE},
                                )
                            image.load()
                            frame_image = image.convert("RGB")
                            images.append(frame_image.copy())
                except ProviderError:
                    raise
                except Exception as exc:
                    raise ProviderError(
                        "Document decoding failed",
                        provider=self.provider_name,
                        operation="decode_document",
                        error_class="InvalidDocument",
                    ) from exc
            if page_count < 1 or page_count > self._max_pages:
                raise ProviderError(
                    "Document page count is outside local OCR limits",
                    provider=self.provider_name,
                    operation="decode_document",
                    error_class="PageLimitExceeded",
                    details={"max_pages": self._max_pages},
                )

            results: list[OCRPageResult] = []
            with tempfile.TemporaryDirectory(
                prefix="invoicetruth-ocr-",
                dir=self._temp_directory,
            ) as temp_dir:
                for index in range(page_count):
                    input_path = Path(temp_dir) / f"page-{index + 1}.png"
                    if document is not None:
                        page = document[index]
                        width, height = page.get_size()
                        scale = self._dpi / 72
                        if (
                            width <= 0
                            or height <= 0
                            or width * scale * height * scale > _MAX_PIXELS_PER_PAGE
                        ):
                            raise ProviderError(
                                "Page dimensions exceed local OCR limits",
                                provider=self.provider_name,
                                operation="render_page",
                                error_class="PixelLimitExceeded",
                                details={"max_pixels": _MAX_PIXELS_PER_PAGE},
                            )
                        bitmap = page.render(scale=scale)
                        bitmap.to_pil().save(input_path, format="PNG")
                    else:
                        images[index].save(input_path, format="PNG")
                    text = await self._run_tesseract(input_path, language)
                    results.append(
                        OCRPageResult(
                            page_number=index + 1,
                            text=text,
                            confidence=None,
                            language=language,
                            bbox_data=None,
                            extraction_method="ocr",
                        )
                    )

            return OCRResult(
                pages=results,
                provider=self.provider_name,
                model_version=None,
                total_pages=len(results),
                processing_time_ms=int((time.monotonic() - started) * 1000),
                cost_estimate="0",
                cost_currency="USD",
                request_id=f"tesseract-{job_id.hex[:12]}",
                raw_response_ref=None,
            )
        finally:
            if document is not None:
                document.close()
            if content_type != "application/pdf" and "images" in locals():
                for image in images:
                    image.close()

    async def _run_tesseract(self, input_path: Path, language: str) -> str:
        try:
            process = await asyncio.create_subprocess_exec(
                self._executable,
                str(input_path),
                "stdout",
                "-l",
                language,
                "--psm",
                "3",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            stdout, _stderr = await asyncio.wait_for(
                process.communicate(),
                timeout=self._timeout_seconds,
            )
        except TimeoutError as exc:
            if "process" in locals() and process.returncode is None:
                process.kill()
                await process.wait()
            raise ProviderTimeoutError(
                provider=self.provider_name,
                operation="extract_text",
                timeout_seconds=self._timeout_seconds,
            ) from exc
        except OSError as exc:
            raise ProviderConfigurationError(
                provider=self.provider_name,
                operation="extract_text",
                details={"reason": "Tesseract could not be started"},
            ) from exc

        if process.returncode != 0:
            raise ProviderError(
                "Local OCR engine failed to process the page",
                provider=self.provider_name,
                operation="extract_text",
                error_class="EngineFailure",
                details={"return_code": process.returncode},
            )
        return stdout.decode("utf-8", errors="replace").strip()

    async def health_check(self) -> ProviderHealth:
        now = datetime.now(UTC).isoformat()
        started = time.monotonic()
        try:
            process = await asyncio.create_subprocess_exec(
                self._executable,
                "--version",
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            stdout, _stderr = await asyncio.wait_for(process.communicate(), timeout=5)
            version = stdout.decode("utf-8", errors="replace").splitlines()[0].strip()
            healthy = process.returncode == 0
        except (OSError, TimeoutError, IndexError):
            version = None
            healthy = False
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=healthy,
            latency_ms=int((time.monotonic() - started) * 1000),
            error_rate=None,
            last_check=now,
            details={"engine_version": version} if version else None,
        )
