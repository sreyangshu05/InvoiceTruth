# Shared Contracts, Types & Validation

**P03-016 status:** **Implemented foundation artifacts; consumer compatibility is partial**  
**Updated:** 2026-12-06

## Current implementation

The repository contains:

- `contracts/openapi/openapi.json`, exported from the FastAPI application by `scripts/export-openapi.py`.
- `contracts/jobs/job-envelope.v1.json`, a language-neutral JSON Schema for the versioned background job envelope.
- `backend/src/invoicetruth/jobs/contracts.py` and `tests/test_job_envelope.py` for backend envelope validation.
- `contracts/typescript/` shared wire types for money, problem responses, and TruthOCR contracts.

The exporter was run with pinned test settings on 2026-12-06 and produced no OpenAPI artifact diff. The job contract test passed in the backend suite. The generated OpenAPI contract and TypeScript definitions exist, but there is no separately generated frontend API client or cross-language compatibility suite. Do not claim full client/server contract generation or compatibility verification.

## Contract rules

- Treat HTTP contracts as serialized wire data; the API enforces authentication, tenant authorization, and domain invariants independently.
- Treat organization IDs as selectors. The backend resolves membership and authorization from persisted identity.
- Keep exact financial values represented as decimal strings with explicit currency. Do not use binary floating-point for authoritative amounts.
- Keep timestamps, calendar dates, opaque identifiers, and currencies distinct in wire schemas.
- Version asynchronous job envelopes independently from HTTP API versions and validate producer payloads before processing.
- Never expose persistence models, provider response objects, stack traces, or private credentials as public contract fields.

## Validation status and remaining work

| Check | Status | Evidence / limit |
|---|---|---|
| OpenAPI generation | **PASS** | Export run completed; generated JSON had no diff. |
| Backend job-envelope validation | **PASS** | `tests/test_job_envelope.py` passed in latest backend suite. |
| Shared TypeScript wire definitions | **PRESENT** | Files exist under `contracts/typescript`; frontend imports and type-checks separately. |
| Generated API client | **NOT IMPLEMENTED** | No generator or client package is configured. |
| Cross-language compatibility suite | **NOT VERIFIED** | No test exercises the same examples through both Python and TypeScript validators. |

Do not add a generator or freeze broader financial limits unless required by approved architecture and product policy. The contract-specific gap is tracked in [known issues](./known-issues.md).
