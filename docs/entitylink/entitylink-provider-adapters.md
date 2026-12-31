# EntityLink Provider Adapters

## Overview

EntityLink uses a provider adapter architecture for OCR, classification, extraction, and matching. This document describes the provider interface contracts and available implementations.

## Provider Registry

All providers are registered through the global `ProviderRegistry` singleton. Providers are initialized at application startup based on environment configuration.

```python
from invoicetruth.truthocr.providers.registry import provider_registry

# Access providers
ocr_provider = provider_registry.select_ocr_provider(
    content_type="application/pdf",
    file_size_bytes=1024*1024
)

classification_provider = provider_registry.get_classification_provider()
extraction_provider = provider_registry.get_extraction_provider()
```

## OCR Providers

### Interface: `OCRProvider`

```python
class OCRProvider(Protocol):
    @property
    def provider_name(self) -> str: ...
    
    @property
    def capability(self) -> ProviderCapability: ...
    
    async def extract_text(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> OCRResult: ...
    
    async def health_check(self) -> ProviderHealth: ...
```

### Implemented Providers

| Provider | Name | Status | Configuration |
|----------|------|--------|---------------|
| Rule-based | `rule_based` | ✅ Implemented | `INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based` |
| Tesseract | `tesseract` | ✅ Implemented | `INVOICETRUTH_OCR_TESSERACT_ENABLED=true` |
| PDF Text | `pdf_text` | ✅ Implemented | `INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true` |
| AWS Textract | `aws_textract` | Contract only | Requires AWS credentials |
| Azure DI | `azure_di` | Contract only | Requires Azure endpoint |
| Google DAI | `google_dai` | Contract only | Requires GCP credentials |

### Rule-Based OCR Provider
- **Use case**: Development, testing, deterministic results
- **Capabilities**: Text extraction from PDF/images via Tesseract
- **Configuration**:
  ```bash
  INVOICETRUTH_OCR_TESSERACT_ENABLED=true
  INVOICETRUTH_OCR_TESSERACT_EXECUTABLE=/usr/bin/tesseract
  INVOICETRUTH_OCR_TESSERACT_TEMP_DIRECTORY=/tmp/ocr
  ```

### Tesseract OCR Provider
- **Use case**: Local OCR processing
- **Dependencies**: Tesseract 4+ installed
- **Supported formats**: PDF, JPEG, PNG, TIFF
- **Configuration**:
  ```bash
  INVOICETRUTH_OCR_TESSERACT_ENABLED=true
  INVOICETRUTH_OCR_TESSERACT_EXECUTABLE=/usr/bin/tesseract
  INVOICETRUTH_OCR_TESSERACT_LANGUAGE=eng
  INVOICETRUTH_OCR_TESSERACT_DPI=300
  INVOICETRUTH_OCR_TESSERACT_MAX_PAGES=100
  ```

### PDF Text Provider
- **Use case**: Extract embedded text from PDFs (no OCR needed)
- **Dependencies**: pypdfium2
- **Use case**: Born-digital PDFs with selectable text
- **Configuration**:
  ```bash
  INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true
  ```

## Classification Providers

### Interface: `ClassificationProvider`
```python
class ClassificationProvider(Protocol):
    @property
    def provider_name(self) -> str: ...
    
    async def classify(
        self,
        text_pages: list[str],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ClassificationResult: ...
```

### Implemented Providers
| Provider | Name | Status |
|----------|------|--------|
| Rule-based | `rule_based` | ✅ |
| Mock | `mock` | Testing only |

### Rule-Based Classification
- **Algorithm**: Weighted keyword/regex pattern matching
- **Document types**: 22 types (invoices, POs, receipts, contracts, etc.)
- **Signals**: Keywords, layout hints, structural patterns
- **Output**: Predicted type, confidence (0-1), matched signals

```bash
INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based
```

## Extraction Providers

### Interface: `ExtractionProvider`
```python
class ExtractionProvider(Protocol):
    async def extract(
        self,
        text_pages: list[str],
        schema: dict[str, Any],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ExtractionResult: ...
```

### Implemented Providers
| Provider | Name | Status |
|----------|------|--------|
| Rule-based | `rule_based` | ✅ |
| Mock | `mock` | Testing only |

### Rule-Based Extraction
- **Algorithm**: Deterministic regex/pattern matching
- **Schemas**: 15 document types (invoice_v1, credit_note_v1, etc.)
- **Features**: Field provenance, normalization, validation
- **Financial safety**: No fabrication, explicit nulls for missing fields

```bash
INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based
```

## Text Extraction Providers

### Interface: `TextExtractionProvider`
```python
class TextExtractionProvider(Protocol):
    async def extract_embedded_text(
        self,
        pdf_bytes: bytes,
        *,
        job_id: UUID,
        correlation_id: str,
        options: dict[str, Any] | None = None,
    ) -> TextExtractionResult: ...
```

### Implemented Providers
| Provider | Name | Status |
|----------|------|--------|
| PDF Text | `pdf_text` | ✅ |

```bash
INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true
```

## Layout Analysis Providers

### Interface: `LayoutProvider`
```python
class LayoutProvider(Protocol):
    async def analyze_layout(
        self,
        document_bytes: bytes,
        content_type: str,
        *,
        job_id: UUID,
        correlation_id: str,
    ) -> LayoutAnalysisResult: ...
```

### Status
| Provider | Name | Status |
|----------|------|--------|
| Layout | Not implemented | Planned |

## Provider Configuration

### Environment Variables
```bash
# OCR Providers
INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true
INVOICETRUTH_OCR_TESSERACT_ENABLED=true
INVOICETRUTH_OCR_TESSERACT_EXECUTABLE=/usr/bin/tesseract
INVOICETRUTH_OCR_TESSERACT_LANGUAGE=eng
INVOICETRUTH_OCR_TESSERACT_DPI=300
INVOICETRUTH_OCR_TESSERACT_MAX_PAGES=100
INVOICETRUTH_OCR_TESSERACT_TEMP_DIRECTORY=/tmp/ocr

# Classification
INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based

# Extraction
INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based

# Provider defaults
INVOICETRUTH_OCR_PROVIDER_TIMEOUT_SECONDS=120
INVOICETRUTH_OCR_PROVIDER_MAX_RETRIES=3
INVOICETRUTH_OCR_COST_LIMIT_PER_DOCUMENT=1.00
INVOICETRUTH_OCR_COST_CURRENCY=USD

# Cloud providers (when configured)
INVOICETRUTH_OCR_AWS_TEXTRACT_ENABLED=false
INVOICETRUTH_OCR_AWS_ACCESS_KEY_ID=
INVOICETRUTH_OCR_AWS_SECRET_ACCESS_KEY=
INVOICETRUTH_OCR_AWS_REGION=us-east-1

INVOICETRUTH_OCR_AZURE_DI_ENABLED=false
INVOICETRUTH_OCR_AZURE_ENDPOINT=
INVOICETRUTH_OCR_AZURE_API_KEY=

INVOICETRUTH_OCR_GOOGLE_DAI_ENABLED=false
INVOICETRUTH_OCR_GOOGLE_PROJECT_ID=
INVOICETRUTH_OCR_GOOGLE_LOCATION=us
INVOICETRUTH_OCR_GOOGLE_CREDENTIALS_JSON=
```

## Provider Capabilities

### Capability Discovery
```python
from invoicetruth.truthocr.providers.registry import provider_registry

# List all registered providers
capabilities = provider_registry.get_capabilities()

# Get capability for specific provider
ocr_cap = provider_registry.get_ocr_capability("tesseract")
```

### Capability Schema
```python
@dataclass(frozen=True)
class ProviderCapability:
    provider_name: str
    stage: str  # 'ocr', 'classification', 'extraction', 'text_extraction', 'layout'
    supported_formats: frozenset[str]
    max_file_size_bytes: int
    max_pages: int
    supported_languages: frozenset[str]
    provides_bounding_boxes: bool
    provides_confidence: bool
    provides_layout_analysis: bool
    estimated_cost_per_page: str
    cost_currency: str
```

## Health Checks
```python
# Check all providers
for provider in provider_registry.all_providers():
    health = await provider.health_check()
    print(f"{provider.provider_name}: {health.healthy}")

# Specific provider
ocr_health = await provider_registry.get_ocr_provider("tesseract").health_check()
```

## Testing Providers

### Mock Providers (Testing Only)
```python
from invoicetruth.truthocr.providers.mock import (
    MockOCRProvider,
    MockClassificationProvider,
    MockExtractionProvider,
)

# Register for testing
provider_registry.register_ocr(MockOCRProvider(delay_seconds=0.01))
provider_registry.register_classification(MockClassificationProvider())
```

### Integration Testing
```bash
# Run provider tests
pytest backend/tests/test_truthocr_providers.py -v

# Test specific provider
pytest backend/tests/test_tesseract_provider.py -v
```

## Adding New Providers

### 1. Implement Interface
```python
class MyOCRProvider(OCRProvider):
    @property
    def provider_name(self) -> str:
        return "my_provider"
    
    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(...)
    
    async def extract_text(self, document_bytes, content_type, *, job_id, correlation_id, options=None):
        # Implementation
        return OCRResult(...)
    
    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(...)
```

### 2. Register Provider
```python
def _register_my_provider(config):
    if config.enabled:
        provider = MyOCRProvider(
            api_key=config.api_key,
            endpoint=config.endpoint,
        )
        provider_registry.register_ocr(provider)
```

### 3. Add Configuration
```python
# In config.py
class Settings(BaseSettings):
    ocr_my_provider_enabled: bool = False
    ocr_my_provider_api_key: str = ""
    ocr_my_provider_endpoint: str = ""
```

### 4. Update Registry
```python
# In providers/registry.py
def _register_provider_from_config(config):
    if config.name == "my_provider":
        _register_my_provider(config)
```

---

## Provider Selection Logic

The registry automatically selects the best provider based on:
1. **Content type** (PDF, image, etc.)
2. **File size** (provider limits)
3. **Configured preferences** (cost, speed, accuracy)
4. **Availability** (health checks)

```python
def get_provider_for_stage(
    stage: str,
    content_type: str | None = None,
    file_size_bytes: int | None = None,
    preferred: list[str] | None = None,
) -> Provider | None:
    """Select best provider for stage."""
    if stage == "ocr":
        if content_type and file_size_bytes is not None:
            return provider_registry.select_ocr_provider(content_type, file_size_bytes, preferred)
    return next(iter(getattr(provider_registry, f"_{stage}_providers").values()), None)
```