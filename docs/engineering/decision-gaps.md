# InvoiceTruth Engineering Decision Gaps

**Prompt:** P03-001 — Complete Project Repository Inspection & Foundation Readiness Assessment  
**Phase:** 03 — Development Environment & Project Foundation  
**Assessment date:** 2026-12-01  
**Purpose:** Record unresolved approvals and technical decisions that block reproducible engineering work.

## Governance and phase gates

| Artifact | Recorded status | Engineering consequence |
|---|---|---|
| [PRD v1.0](../InvoiceTruth_PRD_v1.0.md) | Consolidated Phase 00 baseline, pending decision sign-off | Requirements are not a final approved contract. |
| [P00-014 MVP Definition](../P00-014-MVP-Definition-Feature-Prioritization.md) | Draft, pending stakeholder review | V1 scope and deferred features must be approved before routes, data contracts or code are frozen. |
| [Open Decisions](../InvoiceTruth_Open_Decisions.md) | Action required; unresolved choices intentionally preserved | Do not convert recommendations into approved decisions. |
| [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md) | Final Phase 00 gate assessment: **CONDITIONAL GO** | No coding or infrastructure provisioning before the six blocking decisions and two pilot validation gates are satisfied. |
| Phase 01 architecture | Key architecture/stack/database documents say proposed or recommended for approval | No production vendor, region, provider or architecture sign-off is evidenced. |
| Phase 02 design | Proposed design set; P02-034 says **APPROVED WITH CONDITIONS** for synthetic-data design review/gated prototyping only; approvers not recorded | Does not authorize implementation, production release or accessibility conformance claims. |

## Phase 01 architecture decision register

The repository contains two explicitly numbered architecture decision records. Both are proposals, not accepted ADRs.

| Record | Current status | Proposed decision | Approval gap |
|---|---|---|---|
| [ADR-P01-002 — System Architecture](../architecture/system-architecture-decision.md) | Proposed for approval | Modular monolith for business domains with independently scaled asynchronous workers | Record architecture-owner approval after P00 gate conditions; confirm deployment/queue boundaries |
| [ADR-P01-007 — Database Technology](../architecture/database-technology-decision.md) | Proposed for approval | Managed PostgreSQL as primary transactional system of record, with tenant-scoped controls | Approve geography/residency/vendor and validate runtime-role RLS, migrations, load and restore behavior |
| [P01-001 — Final Technology Stack Recommendation](../architecture/final-technology-stack.md) | Recommended for approval; cloud/provider decisions conditional | React/TypeScript/Vite, FastAPI/Python, PostgreSQL, worker processes and supporting patterns | Approve framework/version/dependency strategy; cloud, OCR, identity, queue and storage vendors are not selected |

## Phase 00 strategic decision register

All decisions below remain in [InvoiceTruth Open Decisions](../InvoiceTruth_Open_Decisions.md) without recorded resolution. The “engineering dependency” column describes what cannot be frozen safely; it is not a decision.

| ID | Open decision | Owner(s) in source | Engineering dependency |
|---|---|---|---|
| D-01 | Launch geography | Product / Business | Locale, currencies/bank formats, supported regions and processor availability |
| D-02 | Deployment model | Engineering / Product | Runtime topology, operations model, cloud/on-prem boundaries and DR design |
| D-03 | Pricing and packaging | Not specified in register | Quotas, feature gates, OCR budget and public pricing content |
| D-04 | Beachhead industry | Product / Business | V1 workflow, matching preset, tolerance defaults and onboarding |
| D-05 | OCR/document extraction strategy | Engineering | **UPDATED (2026-12-31)** — Owner's strict free/open-source directive supersedes the prior cloud OCR selection. Current baseline uses embedded PDF text and rule-based providers, with optional local Tesseract; cloud OCR is not configured. See [owner-decisions-2026-12-29.md](./owner-decisions-2026-12-29.md#5-owner-directive--strict-free-and-open-source-local-baseline-2026-12-31). |
| D-06 | Accounting synchronization depth/timing | Not specified in register | Connector scope, permissions, sync direction and V1.5 boundary |
| D-07 | Data residency and sovereignty | Legal / Engineering | **UPDATED (2026-12-31)** — The prior AWS-region choice is superseded for the current local/self-hosted baseline. Data stays on owner-controlled hardware; no cloud region is provisioned. See [owner-decisions-2026-12-29.md](./owner-decisions-2026-12-29.md#5-owner-directive--strict-free-and-open-source-local-baseline-2026-12-31). |
| D-08 | Matching confidence display | Not specified in register | Candidate explanation, UI language and human-review behavior |
| D-09 | Default auto-reconciliation threshold | Not specified in register | Whether and when automated decisions are allowed; never infer approval from a score |
| D-10 | Document retention | Not specified in register | **APPROVED (2026-12-29)** — **8-year** financial & audit retention, **30-day** soft-delete recovery window, legal-hold blocks all purge; auto-purge remains disabled until staging verification passes. See [owner-decisions-2026-12-29.md](./owner-decisions-2026-12-29.md). |
| D-11 | Multi-entity workspace in V1 | Not specified in register | Tenant/entity model, onboarding and navigation scope |
| D-12 | Offline capability | Not specified in register | Local persistence, sync conflict handling and mobile capture architecture |
| D-13 | External supplier/customer access | Not specified in register | Identity, grant scope, upload/dispute routes and exposure boundary |
| D-14 | Notification channels | Not specified in register | Provider selection, consent, privacy and delivery/retry semantics |
| D-15 | Historical-data migration at onboarding | Not specified in register | Bulk ingestion, quotas, async throughput and migration UX |
| D-16 | API-first versus UI-first / public API direction | Engineering | Contract-first implementation, external API commitments and compatibility/versioning policy |

### Explicit P00-018 coding/provisioning blockers

P00-018 identifies `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, and `D-16` as the six blocking strategic decisions. It additionally requires:

1. An OCR/VLM accuracy and unit-cost benchmark on representative real challan/document samples (target blended cost stated in P00-018: `≤ ₹1.50 / $0.018` per document).
2. Five to ten discovery interviews with Wholesale/Retail owners and Bookkeepers validating willingness to pay and acceptance of the CSV/PDF workflow.

These are mandatory predecessor gates for foundation coding/provisioning under the current Phase 00 gate. An architecture design document existing in Phase 01 does not show that the gate was cleared.

## Architecture choices proposed, not approved

The main Phase 01 recommendations are identifiable but unapproved:

- React + TypeScript + Vite; Tailwind CSS; Radix-based accessible primitives.
- Python + FastAPI/Pydantic; modular monolith, stateless API and separately scaled async worker processes.
- Managed PostgreSQL with exact decimals, tenant-aware authorization/RLS and SQL migrations.
- Private object storage for immutable evidence; managed queue/DLQ for async workloads.
- Managed OIDC pattern; provider not selected.
- OCR adapter/provider direction; OCR vendor/model and any LLM/VLM remain conditional.
- No initial Redis, MongoDB, dedicated search service, microservice-per-domain or Kubernetes commitment.
- Docker, GitHub Actions and OpenTelemetry are recommendations/patterns, not existing configuration or approved providers.

Before any becomes a project dependency, owners must record an approval, exact supported versions, package/lock strategy, environment contract and upgrade policy. Cost, region, residency, processor terms and security controls must be part of the relevant approval.

## Phase 02 handoff and product-design gaps

The [P02-034 Design Readiness Report](../design/DESIGN_READINESS_REPORT.md) and [handoff report](../design/DESIGN_HANDOFF_REPORT.md) record unresolved issues that affect engineering foundation and must remain visible:

- PRD accessibility target is WCAG 2.1 AA; P02-033 evaluates WCAG 2.2 AA. The governing target is not approved.
- Route/screen contract needs reconciliation: public `/` vs application root, untracked `/resources`, missing registration screen ID/route, ambiguous notification/evidence routes, and boundary error routes.
- PayMatch proposes payment-record/allocation routes outside the canonical bank-import routes; purchasing/invoice/quotation paths also differ across sources.
- P02-024–026 describe quotations, partial/complex fulfillment, payment recording and 1:N allocation depth that may exceed the lean MVP/deferred scope. Do not expose these in V1 until scope is approved.
- There is no frozen route-to-API/data/permission/state contract or control-to-provider/feature-flag/server-capability matrix.
- Supplier-performance/discrepancy/forecast metrics require approved formulas, source eligibility, denominators, date basis and freshness/snapshot policy.
- Rendered browser, keyboard, screen-reader, mobile, usability and server-backed authorization evidence is absent.

## Repository and artifact gaps

| Gap | Current evidence | Closure action |
|---|---|---|
| No approved release baseline | PRD pending sign-off; MVP draft; architecture proposed | Record decision owners, version and sign-off; update downstream traceability |
| No Git repository | `git rev-parse --show-toplevel` fails | Establish authorized Git origin and governance before source changes |
| No application/dependency setup | No source, manifests, versions or lockfiles | After gate closure, approve project layout, runtime, package managers and exact supported versions |
| No environment/configuration contract | No `.env` or sample config, no secret integrations | Define safe local/test configuration and secret injection without committing secrets |
| No database or migrations | No schema, migration tool setup or RLS tests | Approve database profile; establish migrations, isolated test DB and tenant-boundary tests |
| No local backing services | No Compose or storage/queue emulator | Select approved local/test service strategy and document parity gaps |
| No executable quality pipeline | No automated tests, lint/type checks, CI or security scans | Define enforceable quality/security gates alongside code foundation |
| Phase 00 numbering gap | P00-016 not present; PRD source corpus identifies P00-001 through P00-015 and additionally P00-017/018 exist | Confirm whether P00-016 was intentionally omitted; do not invent its content or treat it as a blocker without an owner decision |

## Decision closure workflow

1. Product and executive owners record the six P00-018 strategic resolutions and approve scope.
2. Complete OCR cost/accuracy and customer willingness-to-pay / workflow validation; record corpus and interview evidence.
3. Architecture, Security, Privacy/Legal and Operations approve deployment, region/residency, identity, processor and retention choices.
4. Product, Architecture and Frontend reconcile the screen/route/release/API contracts; Security approves capability and field-masking rules.
5. Product/Accessibility owners align WCAG target; design and QA plan rendered validation.
6. Only after the predecessor gates close, approve exact development foundation choices and initialize code/lockfiles/services.

## Related reports

- [Repository Audit](./repository-audit.md)
- [Foundation Readiness](./foundation-readiness.md)
