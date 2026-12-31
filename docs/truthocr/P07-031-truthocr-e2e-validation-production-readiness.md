# P07-031 — End-to-End Validation and Production Readiness

**Rechecked:** 2026-12-04  
**Status:** **BLOCKED — development scaffold only**

## Scope and actual evidence

Repository tests include TruthOCR domain, quality, provider-safety and gated integration modules. Provider-dependent end-to-end scenarios cannot execute against a real OCR provider because none is selected or implemented. Database and object-storage tests require services that have not been started in this validation. Existing historical test counts in prior generated documentation are not evidence for the present repository state.

## Gate matrix

| Capability | Status | Remaining validation |
|---|---|---|
| Pipeline and worker | Partial | Live queue, worker, PostgreSQL and storage integration |
| OCR/classification/extraction providers | Blocked | Approve and implement provider adapters; contract tests |
| Document security scan | Blocked | Scanner integration and quarantine-state tests |
| Cross-tenant isolation | Partial | PostgreSQL A/B read/write denial tests |
| Review and correction | Partial | Persisted document-review assignment/state and API/UI tests |
| Downstream modules | Blocked | Consumer/outbox contracts; absent modules currently report unavailable |
| Cost, latency, accuracy, SLO | Unknown | Real provider and approved representative labeled corpus required |
| Security and privacy | Partial | Live tests, dependency scanning, data handling review; no certification claimed |
| Production deployment | Blocked | Live migrations, seed, services, health checks and hosted CI |

## Required before production use

1. Select provider and approve processing terms, region, retention and cost controls.
2. Implement scanning, lock processing dependencies, and verify hostile-file/resource handling.
3. Apply migrations and seed on PostgreSQL; run cross-tenant denial tests.
4. Execute worker and object-storage integrations using synthetic documents and the selected provider.
5. Add API/frontend review-flow tests and execute hosted CI/security scans.
6. Measure quality on an approved corpus before stating any accuracy or service-level target.

**Decision:** BLOCKED. See `truthocr-phase-validation-results.md` for commands and `truthocr-phase-completion-report.md` for the component matrix.
