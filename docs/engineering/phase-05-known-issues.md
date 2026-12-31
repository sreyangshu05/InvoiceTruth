# Phase 05 Known Issues

**Assessment date:** 2026-12-29
**Disposition:** **IMPLEMENTATION COMPLETE FOR AVAILABLE MODULES; PRODUCTION GATE BLOCKED**

| ID | Severity | Status | Issue / impact | Required closure |
|---|---|---|---|---|
| P5-001 | **CRITICAL** | **OPEN RUNTIME GATE** | OIDC provider lifecycle and browser sign-in/session/logout have not been validated against the running local/deployed app for this assessment; Phase 03/04 readiness remains a prerequisite. | Configure the approved provider outside source control, run the full browser lifecycle, and close Phase 03/04 evidence gates. |
| P5-002 | **HIGH** | **IMPLEMENTED; LIVE CHECK OPEN** | Organization switching revalidates active membership, enforces CSRF, and rotates session credentials. Local SQLite tests pass. | Verify deployed browser and PostgreSQL behavior. |
| P5-003 | **HIGH** | **IMPLEMENTED; POSTGRESQL MATRIX OPEN** | Dashboard/search sources include documents, invoices, obligations, payments/reconciliation aggregates and assigned tasks with tenant/capability filters. Current focused tests do not prove full business-resource RLS with production-like roles. | Run the current-head PostgreSQL A/B read/write matrix under a non-owner role without `BYPASSRLS`. |
| P5-004 | **MEDIUM** | **DESIGN APPROVED; QA OPEN** | Phase 02 design direction is approved. Responsive/keyboard behavior and focus handling are implemented, but comprehensive viewport, screen-reader, and WCAG conformance evidence is missing. | Perform manual assistive-technology and device/viewport review and record results. |
| P5-005 | **MEDIUM** | **IMPLEMENTED FOR AVAILABLE AUDIT SOURCES** | Dashboard charts/KPIs use document, PayMatch, and WorkflowFlow records; activity includes DocumentHub, identity, and WorkflowFlow audit events when the viewer has `audit.read`. | Add more event families only with an authoritative audit source and approved disclosure policy. |
| P5-006 | **RESOLVED IN CODE** | **CLOSED** | Sidebar destinations use server-resolved capabilities and link to implemented routes. | Keep route inventory aligned as modules change. |
| P5-007 | **RESOLVED IN CODE** | **CLOSED** | Logout is CSRF-protected and revokes the server-side session. | Keep production integration checks in the release suite. |
| P5-008 | **HIGH** | **IMPLEMENTED FOR LISTED FLOWS; DELIVERY RUNTIME OPEN** | Workspace search covers documents, entities, purchase orders/invoices, obligations, payment records, and assigned tasks. Workflow assignment creates in-app notifications and queues email jobs; provider/SMTP delivery is separate from the in-app feed. | Run the worker with an approved configured provider and validate deployment. Add more search/feed domains only with an existing source and explicit access policy. |
| P5-009 | **RESOLVED IN CODE** | **CLOSED** | Route inventory and navigation are aligned for implemented tenant destinations. | Maintain route coverage test. |
| P5-010 | **MEDIUM** | **PARTIAL** | Semantic labels, focus treatment, mobile drawer, Escape behavior and focus restoration exist; full assistive-technology/device conformance is not tested. | Complete manual screen-reader and viewport review. |
| P5-011 | **RESOLVED IN CODE; DEPLOYMENT CHECK OPEN** | **IMPLEMENTED** | Dashboard sections can be customized and are stored per user/workspace. Migration `0053` was applied and RLS inspected in local PostgreSQL. | Apply migration to each target deployment and verify access with production roles. |
| P5-012 | **LOW** | **OPEN** | ESLint reports one Fast Refresh warning from the shared layout module. Production build succeeds but its 987.41 kB JavaScript chunk exceeds Vite's 500 kB advisory threshold. | Split non-component exports and code-split large routes when practical. |

The code items named in the prior Phase 05 assessment are implemented for available sources. The Phase 05 production gate remains blocked by provider, PostgreSQL, Phase 03/04, and manual accessibility evidence. See the [completion report](../application-shell/phase-05-completion-report.md) and [validation results](../application-shell/phase-05-validation-results.md).
