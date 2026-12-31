# TruthOCR Integration Contract

**Status:** PROPOSED BOUNDARY; no worker integration

TruthOCR must receive only a stable document identifier and approved processing metadata, then reload the document under a trusted service identity and verify tenant/state/authorization before reading bytes. It must reject quarantined, rejected, deleted, or unavailable documents. Jobs and results need idempotency, schema version, retry/dead-letter behavior, provenance, correlation, and audit.

No OCR provider, extraction schema, queue contract, scanner promotion, worker, or result persistence is implemented or approved. No extraction result is fabricated by DocumentHub.
