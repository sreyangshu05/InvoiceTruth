# Local ClamAV and Tesseract Validation

> **Current Windows validation:** See [Phase 03 validation evidence — 2026-12-28](./phase-03-validation-2026-12-28.md). This report preserves its earlier test state; local Tesseract and Windows Defender now have fresh passing checks. ClamAV remains optional.

**Updated:** 2026-12-08  
**Scope:** Standalone Windows development on D:, without Docker. This report does not establish production readiness.

## Local implementation

- ClamAV 1.5.5 is installed under `D:\DevTools\ClamAV-1.5.5`. The downloaded portable archive's detached signature was verified against the Cisco Talos signing key before extraction. `freshclam` downloaded and validated the current main, daily, and bytecode signature databases.
- The repository `.env` enables the existing fail-closed ClamAV adapter and points it at the local executable, signature directory, and ignored `.local-data` temporary directory. Files remain quarantined if scanning times out, the scanner fails, or signatures are stale.
- Tesseract 5.5.3 is installed under `D:\DevTools\Tesseract-OCR\app`; the English trained data is present. The local settings enable it only for development and tests.
- The OCR adapter uses a bounded subprocess call, no shell, supported PDF/JPEG/PNG/TIFF inputs, page and pixel limits, temporary files under `.local-data`, and cleanup after processing.
- PDF parsing/rendering now uses pinned `pypdfium2==5.15.2`; image decoding uses `Pillow==13.0.0`. PyMuPDF was not added, avoiding its AGPL/commercial licensing path. PDF page preprocessing and extraction use PDFium.
- The standalone-localhost setup selects a private filesystem storage adapter rooted under ignored `.local-data\objects`. The adapter rejects path traversal, writes atomically, and keeps metadata outside object-key paths. Filesystem storage is the default for the current self-hosted baseline; no MinIO or S3-compatible service is required.

## Executed checks

| Command / check | Expected result | Actual result | Status |
|---|---|---|---|
| `clamscan --version` | Local engine responds | ClamAV 1.5.5 | PASS |
| `freshclam` and CVD validation | Current signed databases are downloaded and readable | Main, daily, and bytecode databases downloaded; signature database self-tests passed | PASS |
| ClamAV benign sample | Clean input is accepted | Exit 0, `OK` | PASS |
| ClamAV adapter clean / infected verdict | Clean sample accepted, test signature rejected | Both verdicts exercised with an isolated harmless test signature database | PASS |
| EICAR sample | Official test string is rejected by the engine | Windows Defender removed/blocked the sample before ClamAV could read it; no Defender exclusion was added | NOT RUN TO COMPLETION |
| Tesseract version/language | Local engine and English data available | Tesseract 5.5.3; `eng.traineddata` present | PASS |
| `pytest backend/tests/test_tesseract_provider.py` | Synthetic invoice PNG/PDF OCR succeeds | 3 passed; PDF was rendered through the preprocessing pipeline, and both invoice ID and total were recognized | PASS |
| `pytest backend/tests/test_storage_adapter.py` | Local private storage round-trip and traversal rejection | Added and run with the final focused suite below | PENDING IN THIS REPORT REVISION |
| Focused Ruff and formatting | Changed backend files clean | Ruff passed; formatting passed for OCR/scanner files before filesystem adapter changes | PENDING FINAL RERUN |
| Full TruthOCR lifecycle | Upload, scan, OCR, classification, extraction, and review complete | OCR provider is available; classification/extraction providers and a full authenticated browser journey are still not configured | BLOCKED |

## Boundaries and remaining proof

- The harmless test signature validates the adapter's infected-verdict path; it is not a substitute for a malware-efficacy assessment or a successful EICAR scan.
- The filesystem adapter is only for local development/tests. Do not use it for production or shared deployments.
- A Tesseract OCR result is raw recognized text. It does not verify invoice authenticity, classify the document, or establish correct financial fields.
- Local API/worker integration must be restarted after `.env` changes to load the filesystem and OCR settings. The Keycloak browser callback still requires an interactive sign-in.
- Full Phase 06/07 approval remains blocked by outstanding production-like storage, worker, identity, classification/extraction, retention, and security validation gates.
