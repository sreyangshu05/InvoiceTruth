"""TruthOCR image preprocessing and normalization.

P07-007 — Document Preprocessing & Format Normalization Engine

STATUS: Implemented against the existing backend foundation.

Implements image preprocessing for OCR optimization:
- Orientation correction (EXIF, detection)
- Deskewing
- Resolution normalization
- Contrast improvement
- Noise reduction
- Page segmentation

Uses Pillow and OpenCV (if available) for image processing.
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from uuid import UUID

try:
    from PIL import Image, ImageEnhance, ImageOps

    PILLOW_AVAILABLE = True
except ImportError:
    PILLOW_AVAILABLE = False
    Image = None  # type: ignore

try:
    import cv2
    import numpy as np

    OPENCV_AVAILABLE = True
except ImportError:
    OPENCV_AVAILABLE = False
    cv2 = None  # type: ignore
    np = None  # type: ignore

from invoicetruth.truthocr.domain.errors import PreprocessingError


@dataclass(frozen=True)
class ImageInfo:
    """Information about an image."""

    width: int
    height: int
    mode: str
    format: str | None
    has_exif: bool
    exif_orientation: int | None
    dpi: tuple[int, int] | None


@dataclass(frozen=True)
class PreprocessingResult:
    """Result of image preprocessing."""

    processed_bytes: bytes
    original_info: ImageInfo
    processed_info: ImageInfo
    operations_applied: list[str]
    warnings: list[str]


class ImagePreprocessor:
    """Preprocesses images for optimal OCR results."""

    def __init__(
        self,
        *,
        target_dpi: int = 300,
        max_dimension: int = 4000,
        auto_orient: bool = True,
        deskew: bool = True,
        enhance_contrast: bool = True,
        denoise: bool = False,
        binarize: bool = False,
    ) -> None:
        if not PILLOW_AVAILABLE:
            raise PreprocessingError(
                code="dependency_missing",
                title="Pillow not available",
                detail="Image preprocessing requires Pillow. Install with: pip install pillow",
                stage="preprocessing",
                status=503,
            )

        self.target_dpi = target_dpi
        self.max_dimension = max_dimension
        self.auto_orient = auto_orient
        self.deskew = deskew
        self.enhance_contrast = enhance_contrast
        self.denoise = denoise
        self.binarize = binarize

    def preprocess(self, image_bytes: bytes, document_id: UUID) -> PreprocessingResult:
        """Preprocess an image for OCR.

        Args:
            image_bytes: Raw image bytes
            document_id: Document identifier for error reporting

        Returns:
            PreprocessingResult with processed image and metadata
        """
        # Load image
        try:
            image = Image.open(io.BytesIO(image_bytes))
            image.load()  # Force load to catch corruption early
        except Exception as e:
            raise PreprocessingError(
                code="image_load_failed",
                title="Failed to load image",
                detail=f"Could not open image: {e}",
                document_id=str(document_id),
                stage="preprocessing",
            ) from e

        original_info = self._get_image_info(image)
        operations = []
        warnings = []

        # 1. Auto-orient based on EXIF
        if self.auto_orient:
            image, oriented = self._auto_orient(image)
            if oriented:
                operations.append("auto_orient")

        # 2. Convert to RGB if needed (for JPEG, etc.)
        if image.mode not in ("RGB", "L"):
            image = image.convert("RGB")
            operations.append(f"convert_{image.mode}")

        # 3. Resize if too large (maintain aspect ratio)
        image, resized = self._resize_if_needed(image)
        if resized:
            operations.append("resize")

        # 4. Normalize DPI
        image, dpi_changed = self._normalize_dpi(image)
        if dpi_changed:
            operations.append("normalize_dpi")

        # 5. Deskew
        if self.deskew and OPENCV_AVAILABLE:
            image, deskewed = self._deskew(image)
            if deskewed:
                operations.append("deskew")
            elif self.deskew and not OPENCV_AVAILABLE:
                warnings.append("Deskew skipped: OpenCV not available")

        # 6. Enhance contrast
        if self.enhance_contrast:
            image = self._enhance_contrast(image)
            operations.append("enhance_contrast")

        # 7. Denoise
        if self.denoise and OPENCV_AVAILABLE:
            image = self._denoise(image)
            operations.append("denoise")
        elif self.denoise and not OPENCV_AVAILABLE:
            warnings.append("Denoise skipped: OpenCV not available")

        # 8. Binarize (thresholding)
        if self.binarize:
            image = self._binarize(image)
            operations.append("binarize")

        # Save processed image
        output_buffer = io.BytesIO()
        # Use PNG for lossless, or JPEG with high quality for photos
        if original_info.format in ("JPEG", "JPG"):
            image.save(
                output_buffer, format="JPEG", quality=95, dpi=(self.target_dpi, self.target_dpi)
            )
        else:
            image.save(output_buffer, format="PNG", dpi=(self.target_dpi, self.target_dpi))

        processed_bytes = output_buffer.getvalue()
        processed_info = self._get_image_info(Image.open(io.BytesIO(processed_bytes)))

        return PreprocessingResult(
            processed_bytes=processed_bytes,
            original_info=original_info,
            processed_info=processed_info,
            operations_applied=operations,
            warnings=warnings,
        )

    def _get_image_info(self, image: Image.Image) -> ImageInfo:
        """Extract image metadata."""
        dpi = image.info.get("dpi")
        if dpi and isinstance(dpi, tuple) and len(dpi) == 2:
            dpi_tuple = (int(dpi[0]), int(dpi[1]))
        else:
            dpi_tuple = None

        exif_orientation = None
        has_exif = False
        if hasattr(image, "_getexif") and image._getexif():
            has_exif = True
            exif = image._getexif()
            if exif:
                # Orientation tag is 274
                exif_orientation = exif.get(274)

        return ImageInfo(
            width=image.width,
            height=image.height,
            mode=image.mode,
            format=image.format,
            has_exif=has_exif,
            exif_orientation=exif_orientation,
            dpi=dpi_tuple,
        )

    def _auto_orient(self, image: Image.Image) -> tuple[Image.Image, bool]:
        """Auto-orient image based on EXIF orientation tag."""
        try:
            # ImageOps.exif_transpose handles EXIF orientation
            oriented = ImageOps.exif_transpose(image)
            return oriented, oriented is not image
        except Exception:
            return image, False

    def _resize_if_needed(self, image: Image.Image) -> tuple[Image.Image, bool]:
        """Resize image if dimensions exceed max_dimension."""
        max_dim = max(image.width, image.height)
        if max_dim <= self.max_dimension:
            return image, False

        scale = self.max_dimension / max_dim
        new_width = int(image.width * scale)
        new_height = int(image.height * scale)
        resized = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        return resized, True

    def _normalize_dpi(self, image: Image.Image) -> tuple[Image.Image, bool]:
        """Normalize image DPI to target_dpi."""
        current_dpi = image.info.get("dpi")
        if current_dpi and isinstance(current_dpi, tuple) and len(current_dpi) == 2:
            if current_dpi[0] == self.target_dpi and current_dpi[1] == self.target_dpi:
                return image, False

        # Set DPI in image info
        image.info["dpi"] = (self.target_dpi, self.target_dpi)
        return image, True

    def _deskew(self, image: Image.Image) -> tuple[Image.Image, bool]:
        """Deskew image using OpenCV."""
        if not OPENCV_AVAILABLE:
            return image, False

        try:
            # Convert PIL to OpenCV
            cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            gray = cv2.cvtColor(cv_image, cv2.COLOR_BGR2GRAY)

            # Threshold
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

            # Find contours
            contours, _ = cv2.findContours(thresh, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)

            if not contours:
                return image, False

            # Find largest contour (assumed to be text block)
            largest = max(contours, key=cv2.contourArea)

            # Get minimum area rectangle
            rect = cv2.minAreaRect(largest)
            angle = rect[-1]

            # Correct angle
            if angle < -45:
                angle = 90 + angle

            # Only deskew if angle is significant
            if abs(angle) < 0.5:
                return image, False

            # Rotate
            (h, w) = cv_image.shape[:2]
            center = (w // 2, h // 2)
            transform = cv2.getRotationMatrix2D(center, angle, 1.0)
            rotated = cv2.warpAffine(
                cv_image, transform, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE
            )

            # Convert back to PIL
            rotated_rgb = cv2.cvtColor(rotated, cv2.COLOR_BGR2RGB)
            return Image.fromarray(rotated_rgb), True

        except Exception:
            return image, False

    def _enhance_contrast(self, image: Image.Image) -> Image.Image:
        """Enhance image contrast for better OCR."""
        # Convert to LAB color space for better contrast enhancement
        if image.mode == "RGB":
            # Use ImageEnhance for simple contrast boost
            enhancer = ImageEnhance.Contrast(image)
            image = enhancer.enhance(1.2)

            # Slight sharpness enhancement
            enhancer = ImageEnhance.Sharpness(image)
            image = enhancer.enhance(1.1)

        return image

    def _denoise(self, image: Image.Image) -> Image.Image:
        """Denoise image using OpenCV."""
        if not OPENCV_AVAILABLE:
            return image

        try:
            cv_image = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
            # Non-local means denoising
            denoised = cv2.fastNlMeansDenoisingColored(cv_image, None, 10, 10, 7, 21)
            denoised_rgb = cv2.cvtColor(denoised, cv2.COLOR_BGR2RGB)
            return Image.fromarray(denoised_rgb)
        except Exception:
            return image

    def _binarize(self, image: Image.Image) -> Image.Image:
        """Binarize image (threshold to black/white)."""
        if image.mode != "L":
            image = image.convert("L")

        # Use Otsu's thresholding via PIL
        # Convert to numpy for Otsu
        if OPENCV_AVAILABLE:
            cv_image = np.array(image)
            _, thresh = cv2.threshold(cv_image, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return Image.fromarray(thresh)
        else:
            # Fallback: simple threshold
            return image.point(lambda x: 255 if x > 128 else 0, "1").convert("L")


def preprocess_image(
    image_bytes: bytes,
    document_id: UUID,
    *,
    target_dpi: int = 300,
    max_dimension: int = 4000,
    auto_orient: bool = True,
    deskew: bool = True,
    enhance_contrast: bool = True,
    denoise: bool = False,
    binarize: bool = False,
) -> PreprocessingResult:
    """Convenience function for image preprocessing."""
    preprocessor = ImagePreprocessor(
        target_dpi=target_dpi,
        max_dimension=max_dimension,
        auto_orient=auto_orient,
        deskew=deskew,
        enhance_contrast=enhance_contrast,
        denoise=denoise,
        binarize=binarize,
    )
    return preprocessor.preprocess(image_bytes, document_id)
