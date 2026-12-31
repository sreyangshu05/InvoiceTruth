# InvoiceTruth Design Handoff Report

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-034 - Complete Design System Validation & Developer Handoff  
**Status:** Phase 02 design approval confirmed by user instruction on 2026-12-02; independent conditions remain  
**Decision:** Phase 02 visual/interaction direction approved for Phase 05 shell implementation; not a production or PRD/architecture approval  
**Date:** 2026-12-01

## 1. Purpose and review scope

This report consolidates the P02-001 through P02-033 design outputs into a practical frontend handoff. The review covers product direction, personas and role boundaries, information architecture, screen inventory, visual foundations, shared components, module workflows, financial/evidence semantics, responsive behavior and accessibility. It cross-checks the current Phase 00 PRD/MVP baseline and Phase 01 architecture recommendations while preserving their pending/proposed approval status.

This is not approval of the PRD, architecture, a technology/vendor choice, legal or security claims, production implementation, WCAG conformance, or release scope. Use the handoff for review and gated prototypes; resolve listed conditions before production implementation or release.

## 2. Handoff package

| Deliverable | Purpose |
|---|---|
| [InvoiceTruth Design System](./INVOICETRUTH_DESIGN_SYSTEM.md) | Shared experience principles, visual tokens, financial/evidence presentation, responsiveness, accessibility and release guardrails |
| [InvoiceTruth Screen Specification](./INVOICETRUTH_SCREEN_SPECIFICATION.md) | Canonical screen-ID manifest, proposed routes, audience/release state, implementation profiles and detailed-spec references |
| [Component Implementation Guide](./COMPONENT_IMPLEMENTATION_GUIDE.md) | Component ownership, token use, interaction/state contracts, data safety and implementation quality gates |
| [Design Readiness Report](./DESIGN_READINESS_REPORT.md) | Cross-artifact findings, conditions, owners and release-readiness decision |
| P02-001 through P02-033 detailed design sources | Screen-specific requirements and interactions linked from the manifest and system guide |

The handoff is intentionally layered: every manifest row uses a shared screen profile for its required implementation fields plus the linked module specification for unique screen content and interactions. If the source and profile do not define a required state, resolve it before implementation rather than assume a success state.

## 3. Coverage and review outcome

The screen handoff maps all **66 current screen IDs** from the screen inventory. It records a route proposal, release/audience and access scope, required layout/data/action context, state profile, responsive/accessibility profile and detailed source for each ID. Coverage includes public/identity/setup flows, customer workspace, auditor views, separate staff administration, and system/route-boundary states.

The reviewed design set provides a coherent proposed experience for the V1 AP evidence loop:

- Document ingestion, inspection, extraction correction and source provenance.
- Supplier/PO/delivery/invoice/payment evidence relationships.
- Reconciliation candidates and evidence-backed review, without presenting confidence as proof.
- Discrepancy investigation, approval/task handling, audit history and reporting.
- Organization settings, integrations and staff administration with separate trust boundaries.

Common presentation and interaction contracts are consolidated: semantic status, exact currency/unit context, distinct missing/zero/partial/stale states, server-authoritative outcomes, responsive data presentation, keyboard/focus behavior and permission-aware visibility. Detailed specifications remain authoritative for feature-specific behavior.

## 4. Cross-artifact decisions to preserve

1. **Governance:** The PRD v1.0 is a consolidated baseline pending decision sign-off; P00-014 remains a draft/pending stakeholder review; architecture decisions are recommendations. Do not describe any as finally approved.
2. **Release scope:** V1 is AP-focused and relies on file-based/manual fallbacks. AR/customer experiences and future integrations remain gated; do not activate them through navigation, routes, data, exports or marketing.
3. **Financial truth:** Keep source, normalized, calculated, estimated and potential-exposure values distinguishable. A match, OCR confidence, approval, documentary delivery or provider status is not proof of correctness, settlement or physical delivery.
4. **Trust boundaries:** Enforce tenant and field authorization server-side. Auditor access is explicitly scoped/read-only. Platform staff use a separate identity/application boundary; support access requires an exact, active grant.
5. **Architecture and stack:** The React/TypeScript/Vite, Tailwind, accessible primitives, Python/FastAPI modular monolith, PostgreSQL and separate worker direction is proposed, not an implementation mandate. OCR/provider, deployment, geography and residency decisions remain open.
6. **Accessibility:** Phase 02 evaluates WCAG 2.2 AA, while the PRD currently cites WCAG 2.1 AA. This is an unresolved baseline change, not a conformance claim.
7. **Visual system:** Evidence-first Ledger, light theme, tokens, brand assets and font are proposals. Dark theme is exploratory and not release-ready.

## 5. Route and inventory exceptions

The screen manifest preserves the inventory IDs while documenting the following items for product/route-owner resolution:

| Finding | Handoff treatment | Required decision |
|---|---|---|
| Marketing home proposes `www.<domain>/`, while the route hierarchy uses `/` for the application resolver | Keep the marketing route provisional; do not deploy both at the same origin without a routing decision | Product/engineering chooses host or path separation and updates canonical routes |
| `/resources` appears in the route hierarchy but has no corresponding screen ID | It is not counted as a designed screen or enabled feature | Product decides whether to add an inventory ID/spec or remove the route |
| Registration appears in authentication specifications but has no distinct screen ID/route in the current inventory | Do not silently treat it as an approved route; registration behavior remains documented in the auth source | Product/identity owner decides provider-controlled sign-up vs. first-party registration and registers its route if needed |
| Invitation acceptance and contact verification are represented in the existing inventory as public/identity-boundary screens, while their use requires identity or invite context | Manifest retains source IDs and calls out the authenticated/proof requirements | Route owner confirms classification and guards; audience labels do not grant access |
| Notifications/evidence details may be overlays or embedded views rather than standalone routes | Keep the interaction mode conditional on the detailed source and shell design | Product/design chooses canonical deep-link behavior and adds IDs only if they are standalone screens |
| Error boundaries have no standalone inventory paths | Use the shared system/error profile at the route boundary | Engineering maps concrete errors to safe UI without inventing protected-resource disclosure |
| PayMatch adds `/t/:tenantSlug/payments*`, payment recording, allocation and unallocated-payment routes/IDs beyond canonical bank-import and bank-transaction routes | The screen manifest retains its 66 current IDs; all expanded payment paths remain provisional, not approved V1 routes | Product/Architecture freeze the payment screen IDs, routes, allocation scope and navigation; use “Record payment evidence,” never language implying execution |
| P02-024–026 include quotation review, partial/complex fulfillment and 1:N payment allocation depth that extends beyond the lean MVP/deferred scope | These controls and routes are treated as unavailable pending an explicit release decision | Product updates the release matrix and linked module specs; frontend hides them and server capabilities reject them until approved |
| Purchasing/invoice route choices (`/purchasing`, `/invoices`, nested invoices) differ across module and architecture sources | Keep proposed paths provisional | Product/route owner selects canonical paths and resolves duplicate invoice concepts |
| No frozen screen-to-API/data/permission/state or control-to-provider/feature-flag/server-capability contract exists | The screen profile and detailed sources are a design handoff, not an API contract | Product, Architecture, Security and Engineering approve a release-enablement and API contract before production work |

These are specification/route decisions, not evidence that the underlying screen concepts require visual redesign.

## 6. Implementation handoff requirements

Before a screen enters an implementation sprint:

1. Confirm the screen ID, canonical route, V1 capability and audience/permission using approved product decisions.
2. Read its linked detailed source and apply its screen profile. Identify any missing required field/state and log a decision.
3. Bind only authorized server data; define source/version, amount/currency/unit/date basis and freshness where relevant.
4. Implement loading, empty, filtered-empty, unavailable, denied, partial/stale, error, success and unknown-outcome states as applicable; do not use zero/empty as a silent fallback.
5. Implement responsive reflow and semantic/keyboard/screen-reader behavior, including errors, confirmations, tables/charts and document review.
6. Test route protection, tenant switching, permission revocation, masked fields and reauthorization for consequential actions/downloads.
7. Use synthetic fixtures; do not connect unapproved providers or use live tenant data in prototypes.

The [Component Implementation Guide](./COMPONENT_IMPLEMENTATION_GUIDE.md) defines shared ownership and quality checks. Feature teams own business rules, server authorization, persistence, audit and data fetching; shared components own presentation and interaction mechanics.

## 7. Review conclusion

The design artifacts are sufficiently coherent for stakeholder review and gated, synthetic-data prototyping. The current record does **not** support production approval: PRD/architecture approval, route and release decisions, design identity/token approvals, accessibility-target alignment, and rendered/user validation remain outstanding.

The formal readiness conditions and owners are listed in the [Design Readiness Report](./DESIGN_READINESS_REPORT.md). Reassess the verdict when those conditions are closed and record the approvers and evidence.
