from __future__ import annotations

import asyncio
import io
import os
from pathlib import Path
from uuid import uuid4

import pytest
from PIL import Image, ImageDraw, ImageFont

from invoicetruth.truthocr.preprocessing.pipeline import PreprocessingPipeline
from invoicetruth.truthocr.providers.base import ProviderError
from invoicetruth.truthocr.providers.tesseract import TesseractOCRProvider

TESSERACT_PATH = os.getenv("INVOICETRUTH_OCR_TESSERACT_EXECUTABLE", "")
OCR_TEMP_PATH = os.getenv("INVOICETRUTH_OCR_TESSERACT_TEMP_DIRECTORY", "")


def _provider() -> TesseractOCRProvider:
    if not TESSERACT_PATH or not Path(TESSERACT_PATH).is_file():
        pytest.skip("Local Tesseract executable is not configured")
    if not OCR_TEMP_PATH or not Path(OCR_TEMP_PATH).is_dir():
        pytest.skip("Local Tesseract temp directory is not configured")
    return TesseractOCRProvider(
        executable=TESSERACT_PATH,
        temp_directory=OCR_TEMP_PATH,
        dpi=220,
    )


def _invoice_png() -> bytes:
    image = Image.new("RGB", (1500, 600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype("arial.ttf", 58)
    draw.text((80, 80), "INVOICE INV-12345", fill="black", font=font)
    draw.text((80, 190), "Total: USD 1234.56", fill="black", font=font)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


@pytest.mark.parametrize("as_pdf", [False, True])
def test_local_tesseract_extracts_synthetic_invoice(as_pdf: bool) -> None:
    provider = _provider()
    source = Image.open(io.BytesIO(_invoice_png()))
    if as_pdf:
        pdf = io.BytesIO()
        source.save(pdf, format="PDF", resolution=200)
        data, content_type = pdf.getvalue(), "application/pdf"
        prepared = PreprocessingPipeline(target_dpi=220).process(data, content_type, uuid4())
        assert prepared.total_pages == 1
        data, content_type = prepared.pages[0].image_bytes, "image/png"
    else:
        data, content_type = _invoice_png(), "image/png"

    result = asyncio.run(
        provider.extract_text(
            data,
            content_type,
            job_id=uuid4(),
            correlation_id="synthetic-ocr-test",
        )
    )

    text = " ".join(page.text for page in result.pages).upper()
    assert result.total_pages == 1
    assert "INV-12345" in text
    assert "1234.56" in text
    assert list(Path(OCR_TEMP_PATH).glob("invoicetruth-ocr-*")) == []
    source.close()


def test_local_tesseract_rejects_malformed_pdf() -> None:
    provider = _provider()
    with pytest.raises(ProviderError, match="Document decoding failed"):
        asyncio.run(
            provider.extract_text(
                b"%PDF-not-a-real-document",
                "application/pdf",
                job_id=uuid4(),
                correlation_id="synthetic-invalid-pdf",
            )
        )
