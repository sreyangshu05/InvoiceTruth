# DocumentHub Audit Events

**Status:** PARTIAL

`document_audit_events` records upload, metadata update, archive/restore, and download outcomes with document, organization, actor, correlation ID, reason code, outcome, and timestamp. Upload and metadata lifecycle writes are committed with their audit rows; object storage remains outside the SQL transaction and cleanup is best-effort. Quarantined download denials and storage failures are recorded with safe reason codes.

PostgreSQL append-only enforcement is added by revision `0016_document_audit_append_only`; live migration/trigger verification remains outstanding. Denied/failed coverage is limited to download denials/storage failures; it is not comprehensive. Export/retention policy remains open. Do not treat this table alone as a compliance or tamper-proof audit guarantee.
