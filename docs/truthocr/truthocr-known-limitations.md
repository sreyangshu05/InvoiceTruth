# TruthOCR Known Limitations

**Status:** Development foundation; not production approved  
**Validated:** 2026-12-08

## Verified limitations

### Infrastructure & Runtime (require Owner decisions + provisioning)
- **Cloud OCR providers not selected/configured**: AWS Textract, Azure Document Intelligence, Google Document AI require Owner approval of vendor, region, data handling, cost, and security terms. Credentials not added.
- **Production scanner/storage not provisioned**: Local development uses Windows Defender and filesystem storage. Production provider and object-store choices remain open.
- **Docker runtime not verified**: Compose services (PostgreSQL 18, MinIO, Keycloak) not running. Hosted CI/CD not configured.

### Provider Capabilities (deterministic providers implemented; cloud providers pending)
- **Deterministic providers fully implemented**: rule_based (classification + extraction), tesseract (OCR), pdf_text (embedded text) are fully implemented, tested, and pass E2E tests.
- **Cloud OCR providers not implemented**: AWS Textract, Azure DI, Google DAI adapters have interface contracts only; no SDK adapters implemented.
- **PyMuPDF locked**: pypdfium2 is declared in locked dependencies (replaced PyMuPDF); PDF embedded text extraction works.

### Document Processing & Quality
- **Documents remain quarantined without scanner**: Eligibility requires `security_scan_status == "clean"`; no scanner = no clean = no processing in production.
- **Classification/extraction quality unmeasured for cloud providers**: Deterministic rule_based classification (13 doc types) and extraction (invoice schemas, line items, provenance) are implemented and tested. Cloud provider accuracy, latency, cost unmeasured.
- **No labeled corpus evaluation**: OCR accuracy, classification accuracy, extraction quality, latency, unit cost, and production SLOs are unknown.

### Integration & Downstream
- **Downstream modules not implemented**: EvidenceVault, WorkflowFlow, EntityLink, PurchaseVerify, DeliveryProof, PayMatch are not present as working consumers. DocumentHubIntegrator methods fail explicitly when downstream consumer unavailable.
- **DocumentHub integration complete**: "Process with TruthOCR" button in DocumentHub UI; trigger_ocr_from_documenthub() API; status polling implemented.

### Database & Validation
- **Migrations generated as SQL only**: Migrations 0010–0012, 0017 (RLS) generate valid SQL; no live PostgreSQL 18 server was available to apply migrations or validate tenant constraints and query behavior with non-owner roles.
- **TruthOCR E2E tests now pass**: 8 tests pass using deterministic providers exercising full pipeline (prepare → OCR → classification → extraction → validation).
- **Frontend TruthOCR tests pass**: 28 tests cover OCR text viewer, processing monitor, extraction review, classification review.

### Code Quality & Compliance
- **Lint passes**: Full backend Ruff passes (0 errors); frontend ESLint passes with 3 pre-existing Fast Refresh warnings.
- **No compliance certification**: No data residency approval, retention approval, or security assessment claimed.

## Required before production use

1. **Select and approve cloud OCR provider(s)**: AWS Textract / Azure Document Intelligence / Google Document AI; approve vendor, region, data handling terms, cost controls.
2. **Validate production scanner + storage**: Choose the scanner and object storage for the deployment; verify clean, detection, timeout and outage behavior.
3. **Provision Docker/hosted CI**: Run PostgreSQL 18, MinIO, Keycloak; apply migrations 0010–0017; validate non-owner RLS role; run hosted CI.
4. **Run quality evaluation**: Evaluate on approved labeled corpus; measure accuracy, latency, cost per provider; define SLOs.
5. **Complete security review**: Production assessment, compliance certification, data residency approval, retention approval.

## Current local host update: 2026-12-25

- Windows Defender scanning is enabled in the local `.env`; a benign live scan passed. ClamAV is not required for this Windows development setup.
- Searchable-PDF processing is enabled locally through `pdf_text` plus deterministic `rule_based` classification and extraction. Newly uploaded content must still pass Defender before TruthOCR can read it.
- Tesseract 5.5.3 is installed under ignored `.local-data/tools` and enabled in the local `.env`. Focused image and scanned-PDF tests passed. Cloud OCR providers remain unconfigured; local deterministic extraction quality still needs a labeled-corpus evaluation.
- The current TruthOCR E2E suite passes all 8 tests, including the real queue dispatch path and notification creation.
