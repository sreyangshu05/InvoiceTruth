# TruthOCR Deployment Guide

**Status:** Local searchable-PDF and scanned-file pipelines configured with free Tesseract/deterministic providers and Windows Defender; production providers and storage need setup.

## Local foundation

1. Follow the repository root and backend onboarding instructions.
2. Copy the appropriate example environment file locally; never commit `.env` or provider secrets.
4. Apply Alembic migrations (including 0010–0012, 0017) and seed the development database using the repository's documented commands.
5. Start the API and worker, then use health/readiness endpoints to check infrastructure connectivity.

## TruthOCR providers (current state)

| Provider | Type | Status | Configuration |
|---|---|---|---|
| `rule_based` | Classification + Extraction | **Implemented** | `INVOICETRUTH_OCR_CLASSIFICATION_PROVIDER=rule_based`, `INVOICETRUTH_OCR_EXTRACTION_PROVIDER=rule_based` |
| `tesseract` | OCR | **Implemented** | `INVOICETRUTH_OCR_TESSERACT_ENABLED=true`, `INVOICETRUTH_OCR_TESSERACT_EXECUTABLE`, `INVOICETRUTH_OCR_TESSERACT_TEMP_DIRECTORY` |
| `pdf_text` | Embedded text extraction | **Implemented** | `INVOICETRUTH_OCR_PDF_TEXT_ENABLED=true` |
| `aws_textract` | OCR + Classification + Extraction | **Contract only** | Requires AWS credentials + region |
| `azure_di` | OCR + Classification + Extraction | **Contract only** | Requires Azure endpoint + API key |
| `google_dai` | OCR + Classification + Extraction | **Contract only** | Requires Google project + credentials JSON |

The local `.env` enables Tesseract 5.5.3 from the ignored workspace tool directory, plus `pdf_text` and `rule_based` classification/extraction. `.env.example` enables the searchable-PDF path by default and leaves Tesseract disabled because binaries are not committed. Cloud providers require vendor selection and credentials.

## TruthOCR-specific gate

The provider registry registers deterministic adapters when explicitly configured via environment variables. Cloud providers remain disabled until credentials are supplied. Document eligibility requires `security_scan_status=clean`; no upload is manually marked clean to bypass the scanner.

**Do not enable customer document processing until:**
1. An approved cloud OCR provider is selected and credentials are configured, OR deterministic providers meet quality requirements
2. A trusted scanner is configured (the Windows development `.env` uses Windows Defender; deployment environments must choose and validate their scanner)
3. MinIO/S3 object storage is running
4. All dependencies are pinned (pypdfium2 locked; Tesseract binary path configured)
5. Security/data-handling review is complete

## Validation evidence required for a deployment

- Live `alembic upgrade head` and development seed against PostgreSQL 18.
- Worker/API tests with PostgreSQL and object storage (MinIO/S3).
- Tenant A/B authorization tests against PostgreSQL with non-owner RLS role.
- Scanner quarantine, rejection, timeout, and clean-verdict tests.
- Provider adapter success, timeout, retry, malformed response and secret-redaction tests using synthetic fixtures.
- Frontend processing/review flow tests (OCR text viewer, classification review, extraction review).
- Dependency and container security scans with reviewed results (`npm audit`, `pip-audit`).
- Hosted CI passing on the intended revision.
