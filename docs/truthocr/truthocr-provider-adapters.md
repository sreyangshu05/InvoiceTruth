# TruthOCR Provider Adapter Architecture

**Status:** Provider-neutral interfaces exist; no processing provider is selected or production-ready.

## Implemented boundary

The provider contracts in `backend/src/invoicetruth/truthocr/providers/base.py` describe OCR, embedded text, classification, extraction, and layout operations. The registry in `providers/registry.py` only attempts explicitly configured providers. It does not install mock providers as a fallback.

## Current implementation status

| Adapter | Status | Notes |
|---|---|---|
| OCR provider | Not implemented | No AWS, Azure, or Google SDK adapter exists in the repository |
| PDF embedded text | Partial | PyMuPDF-facing code exists but PyMuPDF is absent from the pinned dependency lock |
| Classification | Not implemented | Provider contract/config field exists; no implementation |
| Structured extraction | Not implemented | Provider contract/config field exists; no implementation |
| Layout analysis | Not implemented | Provider contract/config field exists; no implementation |
| Mock provider | Test utility only | Must be explicitly injected in tests; never a production fallback |

## Provider selection and secrets

No vendor is approved by this document. Do not enable provider configuration until the product owner approves provider, region, data handling, retention, security controls, contractual terms, and cost limits. Credentials belong in the user's deployment secret store or local `.env`; they must not be committed or logged. No credentials are required to remain in source control for this phase.

## Runtime behavior

When no real provider is registered, provider-dependent OCR/classification/extraction work fails as unavailable. The pipeline must not create synthetic text, confidence values, classifications, field values, or completion events. Embedded PDF support remains blocked until its runtime dependency is declared, pinned and installed. Document eligibility additionally requires a trusted clean malware/content scan; no scanner adapter currently exists.

## Required adapter acceptance checks

- Contract tests for supported formats, page/file limits, error mapping and retries.
- Credential redaction in logs and persisted error data.
- Provider timeout, rate-limit, malformed-response and unavailable tests.
- Tenant-aware usage/cost attribution and configured hard limits.
- Synthetic document fixtures and reviewable raw-output provenance.
- Security and data-handling approval before processing customer files.
