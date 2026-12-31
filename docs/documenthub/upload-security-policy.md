# DocumentHub Upload Security Policy

**Status:** Development controls and Windows Defender adapter implemented and live-checked on the local Windows host
**Assessment date:** 2026-12-24

## Enforced by the current API

- Upload requires an authenticated session, a server-resolved active organization membership, `document.upload`, and CSRF validation.
- The browser's filename is reduced to a basename and rejected if it contains control characters. Storage keys use the verified organization UUID and a server-generated UUID only.
- The configured request body limit is enforced by middleware; the upload route also reads in bounded 64 KiB chunks and rejects above the configured cap.
- Accepted formats are currently PDF, JPEG, PNG, and TIFF. Extension, declared MIME type, and magic bytes are checked server-side. Other formats remain rejected even when older utility code or Phase 01 proposals mention them.
- Actual byte length and SHA-256 are calculated server-side. Supplied size/checksum are optional comparison values and mismatches are rejected.
- Idempotency keys are scoped to the organization and the same key with different bytes conflicts. Retrying the same content returns the prior record rather than writing a second document.
- With scanner disabled, newly stored items stay `security_scan_status=quarantined`; download requires clean state. The scanner can use ClamAV or Windows Defender. The Windows adapter writes a temporary file into the configured private temp directory, checks that the Defender service is running and signatures are no older than the configured limit, then calls `MpCmdRun.exe -Scan -ScanType 3 -File <path> -DisableRemediation`. Only exit code 0 is accepted as clean; detections, scan errors, timeouts, unavailable service state, or stale signatures fail closed. Defender is discovered from the current Windows platform directory when no executable is set. The local `.env` is now enabled for Windows Defender with a 48-hour signature-age limit and 60-second scan timeout. A live benign sample returned clean without changing Defender settings.
- Storage credentials and object keys are not returned by document response schemas.

## Limitations and required approval

Magic bytes are only a format signal; they do not prove a PDF/image is well-formed or benign. Antivirus scanning does not replace parser sandboxing. The Windows integration has only been live-checked with benign bytes; malware-signature validation and production service-account behavior remain unverified. Quarantine bucket separation, preview generation, scanner outage/retry worker, and MinIO integration have not been verified. Local development uses private filesystem storage; no production storage provider or region is selected.

The API's default configured request cap is 1 MiB including multipart framing; the browser uses an approximately 1 MB convenience check. This is a development configuration, not an approved production business limit. Reconcile limits with the runtime configuration before changing deployment settings.

No document content, password, or token should be written to logs. Current API error messages are generic for storage and scanner failures. Scanner behavior is unit-tested; live malware-signature detection, PostgreSQL RLS tests with a restricted non-owner role, and independent security review remain open. Microsoft documents that scan exit code 0 may also mean malware was remediated; this adapter uses `-DisableRemediation`, so a detection cannot be silently remediated and misreported as clean. See [Microsoft Defender command-line arguments](https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus).
