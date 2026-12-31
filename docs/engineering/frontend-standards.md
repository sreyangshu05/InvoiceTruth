# InvoiceTruth Frontend Engineering Standards

**Prompt:** P03-008 — Frontend Engineering Standards & Shared Configuration  
**Assessment date:** 2026-12-01  
**Status:** **Proposed conventions only — no frontend application or enforceable configuration**

## 1. Decision and scope

The repository currently has no frontend source, manifest, TypeScript configuration, linter/formatter, CSS tooling, test runner or CI. The Phase 01 React/TypeScript/Vite stack and Phase 02 component/token specs remain proposals; P00-018's coding gate remains open. Therefore this document records standards for approval but does **not** create ESLint, Prettier, TypeScript, Stylelint, bundler or package-manager configuration.

The P02 component handoff explicitly instructs teams to implement after approval gates and to stop when requirements conflict. These conventions do not make a design/architecture proposal approved and do not authorize a frontend scaffold.

## 2. Conditional TypeScript standards

If React + TypeScript is approved:

- Enable strict type checking. Candidate compiler checks to review include `strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`, `noImplicitOverride`, `noFallthroughCasesInSwitch`, and `useUnknownInCatchVariables`. Confirm compatibility with the chosen compiler, generated API client and libraries before pinning.
- Keep browser code typed against browser APIs; do not include server-only Node types in the client build unless a specific approved tool requires them.
- Avoid `any`, unsafe type assertions and non-null assertions. Validate network, storage and URL data at boundaries; TypeScript types do not validate runtime input.
- Model domain states as discriminated unions where that prevents invalid UI states; do not duplicate authoritative backend business rules in client types.
- Treat currency and exact amounts as typed decimal strings plus explicit currency code. Never use binary floating-point arithmetic for authoritative financial calculations.
- Generate API request/response types from the approved OpenAPI schema. Do not hand-maintain parallel definitions.
- Keep path alias definitions identical between TypeScript and the approved bundler; CI must fail on an unresolved alias.

These are recommendations, not a checked-in `tsconfig.json` or a claim that TypeScript is approved.

## 3. Linting, formatting and imports

After the language/runtime and package manager are approved:

- Select one maintained linter and one formatter compatible with the approved React/TypeScript toolchain. Pin them in the frontend lockfile; do not depend on global executables or editor-only behavior.
- Run lint and format checks in CI and document exact local commands. Avoid conflicting rules where the formatter and linter both rewrite style.
- Require a clean check (no auto-fix) in CI; run an explicit formatter only to apply changes.
- Keep import ordering deterministic: framework/built-ins, external packages, approved internal aliases, then relative imports, with type-only imports explicit where supported.
- Ban circular imports across feature boundaries and deep imports into another module's private implementation.
- Do not add lint suppression without a narrow scope and explanation. Do not disable accessibility/security checks globally to get a green build.
- Add CSS linting only if the selected CSS/toolchain and actual codebase warrant it; avoid adding a tool solely to satisfy a checklist.

Exact linter/formatter, plugin set, import rule and command names remain unselected until toolchain approval.

## 4. Component and folder organization

Use the approved screen/component inventory and avoid creating placeholder business modules. Once the repository layout is ratified, group code by user-facing route or bounded feature, with shared UI primitives kept separate from domain behavior.

Candidate conventions:

- React components and component files: `PascalCase` (for example `DocumentStatusBadge.tsx`).
- Hooks: `useThing` (`useDocumentFilters.ts`); hooks contain reusable React state/effect behavior, not hidden persistence or authorization.
- Non-component functions, variables and props: `camelCase`.
- Types/interfaces: `PascalCase`; use names that describe meaning and avoid redundant `I` prefixes.
- Constants: `UPPER_SNAKE_CASE` only for true module-level constants; otherwise `camelCase`.
- Directories: lowercase `kebab-case` for features and route segments; use one consistent convention after repository approval.
- Co-locate a component, its styles (if local), focused tests and story/example only when they have a real implementation and consumer. Do not create empty feature folders.
- Shared components are justified by recurring use or critical accessibility behavior; feature-specific workflows stay with the feature.
- Keep API transport, runtime validation, UI state and domain presentation at explicit boundaries.

The candidate repository layout is in [Repository Architecture](./repository-architecture.md) and remains unapproved. No source folders are established by this document.

## 5. CSS and design-system use

Follow the [Component Implementation Guide](../design/COMPONENT_IMPLEMENTATION_GUIDE.md) only after its design approvals:

- Consume canonical semantic/component tokens rather than raw palette values or copied prototype CSS.
- Treat the design JSON as proposed until visual/token approvals are recorded. Keep design tokens in the canonical design source and avoid a second manually maintained runtime token source.
- Use semantic class names/utilities that communicate role; avoid global element selectors that cause cross-feature leakage.
- Scope styles to a component or explicit design-system layer. Avoid `!important`, inline style overrides and one-off colors/sizes without documented need.
- Respect responsive reflow, text zoom, reduced motion and keyboard focus. Do not hide content or indicate status only through color.
- Keep source financial documents visually faithful. Never apply theme filters that alter evidence.
- Do not bundle Inter or other font files until license, glyph coverage and distribution are approved. Use documented system fallbacks in the interim.
- Dark theme remains exploratory; do not ship it by default without its approval and rendered validation.

Tailwind is a proposal, not a selected or installed tool. CSS conventions must be adapted if another styling approach is approved.

## 6. Reusable hooks, state and data access

- Hooks should have one clear responsibility, stable dependencies and predictable cleanup. Avoid effects for values that can be derived during render.
- Keep server state and client presentation state distinct. Client caches are never authoritative for tenant access, workflow state or financial correctness.
- On tenant switch, sign-out, permission revocation or session expiry, clear tenant-scoped client data and pending sensitive view state before rendering the next context.
- Represent loading, error, empty, partial/stale, permission-revoked and success states explicitly. Do not silently substitute zero, empty collections or success-shaped fallback data for a failed request.
- Re-check consequential action result/status after ambiguous network failures before offering retry; do not create duplicate financial effects.
- Components receive authorized, normalized data and format it for display; they must not invent matching, approval, settlement or reconciliation decisions.

Data-fetching, routing, state and form libraries are not selected. Establish their conventions only after API, session and route contracts are approved.

## 7. Error handling

- Handle expected API/domain errors as typed safe outcomes and preserve the design's recovery path.
- Unknown exceptions are sanitized at the boundary, correlated where a safe identifier exists, and reported through an approved telemetry service once one is selected.
- Never render stack traces, SQL, provider responses, environment values, access tokens, signed URLs or internal exception details to the user.
- Error boundaries should contain render failures, offer a safe retry/navigation path, and not claim that a failed mutation did not occur if its outcome is unknown.
- Use durable status/history for consequential or asynchronous outcomes; a toast alone is insufficient.
- Do not catch and ignore errors or convert them into empty/zero/success state.

## 8. Accessibility conventions

The accessibility source documents are proposals and conflict on the governing target: the PRD states WCAG 2.1 AA while P02-033 evaluates WCAG 2.2 AA. Resolve that before making a conformance claim or freezing accessibility CI thresholds.

Regardless of final target:

- Prefer semantic HTML and native controls; custom widgets must implement their keyboard, name/role/value and focus patterns.
- Associate labels, descriptions, required state and field errors programmatically. Placeholders are not labels.
- Keep focus visible and unobscured, preserve logical order, support keyboard-only interaction and return focus from dialogs/drawers.
- Announce async status and validation changes with concise accessible messaging without moving focus for routine updates.
- Pair statuses/errors with text, not color alone. Provide accessible equivalents for charts and document visual highlights.
- Provide non-drag alternatives, reduced-motion behavior, zoom/reflow support and appropriately sized touch targets.
- Test rendered component states using automated checks plus keyboard and screen-reader review; static token checks are not conformance evidence.

## 9. Frontend code-review requirements

For each UI change, reviewers should check:

- Approved route/screen ID, release state, role/audience and feature-capability behavior.
- API contract/source, explicit loading/error/empty/partial/success states and safe recovery.
- Tenant switch, permission revocation, session expiry and protected-data clearing.
- No client-side authorization claims or hidden-but-serialized sensitive fields.
- Exact money/currency display and no inferred verified/approved/settled state.
- Keyboard, focus, accessible name/label/error/status, responsive behavior and reduced motion.
- Token usage, font/license status and no accidental design-system drift.
- Tests, lint/format/typecheck/build output and any unvalidated conditions.
- No secrets, real customer documents, tokens, private URLs or sensitive telemetry.

Security, privacy, authorization, financial logic, shared contract or dependency changes require review by the approved corresponding owner. Reviewer identities, required CI checks and `CODEOWNERS` remain unconfigured because ownership/remote governance is not yet established.

## 10. Enforceability and validation status

| Requirement | Status |
|---|---|
| Strict TypeScript configuration | **Not configured** — TypeScript/frontend stack unapproved and no app exists. |
| Lint configuration | **Not created** — linter and package manager unselected. |
| Formatter configuration | **Not created** — formatter and package manager unselected. |
| Import/component/folder/CSS conventions | **Documented as proposals** |
| Hooks/error/accessibility/review guidance | **Documented as proposals**, based on Phase 02 and security handoff |
| Lint and format checks | **Not run** — no source, manifests or tool configuration. |
| Configuration validated against actual application | **Not possible** — no application exists. |

The acceptance criterion “frontend code follows consistent, enforceable engineering standards” is **not met** because there is no frontend code or enforceable toolchain. Do not claim linting or formatting passes.

## Related documents

- [Frontend Foundation](./frontend-foundation.md)
- [Technology Stack Decision](./technology-stack.md)
- [Technology Compatibility](./technology-compatibility.md)
- [Toolchain](./toolchain.md)
- [Repository Architecture](./repository-architecture.md)
- [Component Implementation Guide](../design/COMPONENT_IMPLEMENTATION_GUIDE.md)
- [Accessibility Specification](../design/accessibility-specification.md)
- [P02-034 Design Readiness](../design/DESIGN_READINESS_REPORT.md)
- [P00-018 Risk & Feasibility](../P00-018-Risk-Feasibility-Assessment.md)
