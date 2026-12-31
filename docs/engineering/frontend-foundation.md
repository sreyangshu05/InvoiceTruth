# InvoiceTruth Frontend Foundation

**Prompt:** P03-007 — Frontend Application Scaffolding  
**Assessment date:** 2026-12-01  
**Status:** **BLOCKED — frontend application not scaffolded**

## 1. Decision

Do not create a React/Vite application, install dependencies, add route/style/configuration files, or run a frontend server yet.

The current source-of-truth documents show:

- [P00-018](../P00-018-Risk-Feasibility-Assessment.md) is a **CONDITIONAL GO** and explicitly says coding or infrastructure provisioning must not begin until `D-01`, `D-02`, `D-04`, `D-05`, `D-07`, `D-16` and its two pilot validation gates are resolved.
- The Phase 01 framework recommendation remains unapproved. [Technology Stack Decision](./technology-stack.md) records no approved technologies or package versions.
- The P02-034 design report says **APPROVED WITH CONDITIONS**, with scope limited to synthetic-data design review and gated prototypes. It states approvals are not recorded and calls out open product, architecture, route, visual, accessibility and API-contract conditions.
- [Foundation Readiness](./foundation-readiness.md) explicitly authorizes documentation and decision closure only; application scaffolding is held.

The Phase 02 handoff is not an authorization to disregard the Phase 00 coding gate. No approver or evidence was found that closes the gate. This report documents the frontend plan and actual blockers; it is **not** an implemented frontend.

## 2. Repository and stack inspection

At assessment time the repository has a local Git repository on `main`, but its working tree contains documentation and Git policy files only. There are no frontend source files, application manifests, runtime pins, lockfiles, build scripts, test setup, CI workflows or browser application to run.

Phase 01 proposes:

- React + TypeScript + Vite for a static client.
- Tailwind CSS and Radix-based accessible primitives.
- OpenAPI-generated frontend API contracts.

These are recommendations, not approved dependencies. The exact Node/TypeScript/package-manager versions and routing/state/form/data-fetching choices remain undecided. See [Toolchain](./toolchain.md), [Runtime Versions](./runtime-versions.md), and [Technology Compatibility](./technology-compatibility.md).

## 3. Design sources and implementation constraints

The design artifacts provide a useful conditional basis for implementation, but each is still governed by the approval status and exceptions in [P02-034 Design Readiness](../design/DESIGN_READINESS_REPORT.md).

| Concern | Source | Current constraint |
|---|---|---|
| Application shell | [Application Shell](../design/application-shell.md) | Proposed, approval pending. Customer, auditor and platform-staff trust boundaries must remain separate; route/screen exceptions remain unresolved. |
| Design system | [InvoiceTruth Design System](../design/INVOICETRUTH_DESIGN_SYSTEM.md) | Consolidated proposal; not approved against a final PRD/architecture baseline. Future/conditional features must remain disabled. |
| Component behavior | [Component Implementation Guide](../design/COMPONENT_IMPLEMENTATION_GUIDE.md) | Framework-agnostic guidance; React/Tailwind/Radix are recommendations only. Components must not own authorization or financial rules. |
| Color tokens | [Color token JSON](../design/tokens/color-tokens.json) and [Design Token Architecture](../design/design-tokens.md) | Token metadata says `proposed`. Light theme is the initial target proposal; dark theme is exploratory and not approved. |
| Typography | [Typography token JSON](../design/tokens/typography-tokens.json) and [Typography System](../design/typography-system.md) | Inter is a candidate; license, glyph coverage and bundling are unresolved. Use system fallbacks until approved; do not download/embed fonts now. |
| Spacing and layout | [Spacing token JSON](../design/tokens/spacing-tokens.json) and Application Shell | Proposed dimensions and responsive breakpoints only; no application CSS exists. |
| Accessibility | [Accessibility Specification](../design/accessibility-specification.md) and P02-034 | PRD references WCAG 2.1 AA while design evaluates 2.2 AA. The governing target and rendered validation remain open. |
| Routes and screens | [Screen Specification](../design/INVOICETRUTH_SCREEN_SPECIFICATION.md), [Route Hierarchy](../design/route-hierarchy.md), P02-034 conditions | Registration, `/resources`, public/application `/`, payment and purchasing route conflicts require resolution before route guards or navigation are frozen. |
| API/data/permissions | P02-034 conditions C-08 and C-11 | No frozen screen-to-API/data/permission/state contract or control-to-provider/capability matrix exists. Do not invent backend calls or mock behavior that appears authoritative. |

Use the canonical token JSON as the design proposal source if design and product approvals are obtained. The static gallery CSS is a prototype mapping, not an application stylesheet. Do not copy token values into a new app before the visual system is ratified.

## 4. Conditional implementation outline

After the Phase 00 coding gate and applicable product/architecture/design approvals are recorded, implement only the agreed foundation:

1. Use the approved repository structure and exact locked package/runtime versions. The current candidate monorepo structure is documented in [Repository Architecture](./repository-architecture.md), but is not approved.
2. Create the smallest approved React/TypeScript/Vite client with a single entry point and explicit build/dev scripts.
3. Configure path aliases in both TypeScript and the bundler, with a compile/build check preventing alias drift.
4. Add a typed environment schema for only the values the actual frontend requires. Public bundle configuration must contain no secrets. See [Environment Configuration](./environment-configuration.md).
5. Add route definitions only from the ratified route manifest and feature-capability policy. Keep future, conditional and unauthorized routes unavailable.
6. Implement a semantically structured shell only after shell audience, route map, roles, approved logo/assets and tokens are signed off.
7. Consume semantic tokens through the selected styling/build approach; use a system font fallback unless Inter distribution is approved.
8. Add an error boundary that presents a safe recovery state without showing stack traces or sensitive data, a loading component with accessible status, and a not-found route that does not reveal protected resource existence.
9. Keep server authorization and domain decisions authoritative. Do not add pretend API data or business modules.
10. Add focused unit/component/routing tests, browser tests and rendered accessibility checks before claiming the foundation is verified.

This outline intentionally does not choose route libraries, state/form/data-fetching libraries, component package strategy, test versions or environment variable names: those choices are not approved.

## 5. Requested validation status

| Validation | Result |
|---|---|
| Frontend dev server starts | **Not run** — no application or approved dependencies exist. |
| Application loads in browser | **Not run** — no frontend entry point exists. |
| Route behavior | **Not run** — route contract is unresolved and no router exists. |
| Global styles/tokens load | **Not run** — no application stylesheet exists; design tokens remain proposed. |
| Production build | **Not run** — no manifest/build scripts exist. |
| TypeScript/path-alias validation | **Not run** — no `tsconfig`, source or bundler config exists. |
| Accessibility/rendered design validation | **Not run** — no rendered application; governing WCAG target and design approvals are unresolved. |

No packages were installed and no runtime files or application directories were added. This prevents an unapproved implementation from being mistaken for a validated production foundation.

## 6. Blockers to close before implementation

1. Resolve the P00-018 strategic decisions and OCR/user pilot gates, then record that coding may proceed.
2. Approve the Phase 01 frontend stack and runtime/toolchain, including package manager and exact compatible versions.
3. Obtain Product/Design/Architecture approvals for the shell, route map, screen release states, logo/visual direction, tokens, font licensing and component library.
4. Resolve WCAG 2.1 AA vs 2.2 AA and approve the rendered accessibility test plan.
5. Freeze route-to-API/data/permission/error/loading/empty/success contracts and capability enforcement.
6. Establish supported browsers/operating systems and the repository CI/test strategy.
7. Implement only the minimum app shell; run the dev server, browser route checks, style/token checks, typecheck, unit tests and production build. Record actual outputs here.

## 7. Acceptance status

The acceptance criterion “a working frontend application exists with the approved foundational design configuration” is **not met**: the necessary implementation and design approvals are absent. The document requirement is satisfied by this blocker/implementation record; the application scaffold and its requested runtime validations remain explicitly outstanding.

## Related documents

- [Foundation Readiness](./foundation-readiness.md)
- [Decision Gaps](./decision-gaps.md)
- [Technology Stack Decision](./technology-stack.md)
- [Toolchain](./toolchain.md)
- [Environment Configuration](./environment-configuration.md)
- [Repository Architecture](./repository-architecture.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
- [P02-034 Design Readiness](../design/DESIGN_READINESS_REPORT.md)
- [Component Implementation Guide](../design/COMPONENT_IMPLEMENTATION_GUIDE.md)
