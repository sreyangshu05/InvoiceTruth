# InvoiceTruth Low-Fidelity Wireframe Index

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-007 - Low-Fidelity Wireframe Design  
**Status:** Structural concepts; stakeholder approval and usability validation pending  
**Date:** 2026-12-01

## 1. Purpose and conventions

These are low-fidelity structural wireframes for the 25 screens requested in P02-007. They communicate layout, information order, controls, dialogs and responsive behavior without decorative styling. ASCII boxes represent content regions, not final pixel measurements.

The recommended Evidence-first Ledger direction remains unchanged. Wireframes use neutral labels and structural emphasis only; they do not prescribe final color, typography, branding, spacing tokens or component library.

- **V1:** MVP workflow.
- **V1.5 / Conditional / TBD / Staff:** Not active V1 unless the scope or capability is explicitly approved and implemented.
- `APP HEADER` and `WORKSPACE SIDEBAR` refer to the shared authenticated shell. They are omitted for public and focused identity screens.
- Sidebars and actions are capability-filtered, but the backend remains authoritative for access and field masking.
- Use synthetic data only in prototypes.

## 2. Wireframe files

| Wireframe group | Screens | Release notes |
|---|---|---|
| [01 - Public, identity, onboarding](./wireframes/01-public-identity-onboarding.md) | 1. Landing page; 2. Registration; 3. Login; 4. Forgot password; 5. Business onboarding | Marketing site is TBD and separate-origin. Registration/auth methods follow provider approval. |
| [02 - Dashboard and documents](./wireframes/02-dashboard-documents.md) | 6. Main dashboard; 7. Document list; 8. Document detail; 9. OCR review | V1. |
| [03 - Suppliers, procurement and money records](./wireframes/03-suppliers-procurement-payments.md) | 10. Supplier list; 11. Supplier detail; 12. Customer list; 13. PO list; 14. PO detail; 15. Delivery records; 16. Payment records | Customer list is V1.5 AR/O2C, not V1. |
| [04 - Reconciliation and evidence](./wireframes/04-reconciliation-exceptions-evidence-reports.md) | 17. Reconciliation workspace; 18. Discrepancy list; 19. Discrepancy detail; 20. Evidence vault; 21. Reports | V1 core, with V1 report limits. |
| [05 - Integrations and administration](./wireframes/05-integrations-users-settings-admin.md) | 22. Integration management; 23. User management; 24. Organization settings; 25. Administration dashboard | Integrations are conditional; platform administration is staff-only and separate from customer workspace. |

## 3. Shared layout and behavior

### Authenticated desktop shell

```text
+----------------------------------------------------------------------------------+
| APP HEADER: Org context | Global search | Quick action | Notifications | Profile |
+----------------------+-----------------------------------------------------------+
| WORKSPACE SIDEBAR    | BREADCRUMB / PAGE TITLE                   [Primary action] |
| Overview             +-----------------------------------------------------------+
| Documents            | Main information / work area                              |
| Purchasing           |                                                           |
| Deliveries           |                                                           |
| Payments             |                                                           |
| Reconciliation       |                                                           |
| Exceptions           |                                                           |
| Tasks                |                                                           |
| Reports & Audit      |                                                           |
| Settings*            |                                                           |
+----------------------+-----------------------------------------------------------+
*Only when an authorized settings destination exists.
```

### Responsive rule

At narrow widths, collapse the workspace sidebar to an accessible menu, keep organization/page context and primary action visible, stack panels in task order, convert dense tables to labeled cards/row details, and preserve keyboard/screen-reader access. Mobile capture screens use the camera/file picker first. Do not solve narrow layouts by hiding currency, sign, UOM, status meaning, or a required action.

### Shared modal and state rule

Use dialogs only for focused confirmation, destructive/revocation actions, short creation forms, or contained context. Complex review and investigation live on a page. Every wireframe file specifies dialog use, table/form presence, loading/empty/error/success states, and mobile behavior for its screens. A queued upload/export, approval, match or evidence link must not be presented as settled payment or physical delivery.

## 4. Related design sources

- [High-Fidelity Design Specification](./high-fidelity-design-specification.md)
- [High-Fidelity Screen Gallery](./high-fidelity-screens/prototype.html)
- [Visual Review](./visual-review.md)
- [Screen Inventory](./screen-inventory.md)
- [Screen Specifications](./screen-specifications.md)
- [Screen Role Matrix](./screen-role-matrix.md)
- [Information Architecture](./information-architecture.md)
- [Design Direction](./design-direction.md)
- [Usability Test Scenarios](./usability-test-scenarios.md)

