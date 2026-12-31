# P07-029 — DocumentHub Integration Status

**Status:** Partial; local DocumentHub status/job linkage only.

## Implemented

- DocumentHub can request local TruthOCR job preparation using tenant-scoped identifiers.
- Status retrieval reads local OCR job, classification and extraction records.
- Processing completion can update the local document processing status.

## Not implemented

- No configured event broker/outbox consumer contract exists for downstream delivery.
- EvidenceVault, WorkflowFlow, EntityLink, PurchaseVerify, DeliveryProof and PayMatch are not present as working consumer modules.
- Calls to downstream methods now raise `NotImplementedError` instead of returning fabricated IDs, matches, or success.
- External provenance persistence is unavailable.

## Required follow-up

Define versioned event contracts, transactional outbox delivery, idempotency, retry/dead-letter policy, tenant authorization, and consumer ownership. Implement and integration-test each consumer before advertising the corresponding feature.
