# InvoiceTruth Public Website Design

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-017 - Public Website & Landing Page Design  
**Status:** Proposed design; public domain, launch scope and content approval pending  
**Date:** 2026-12-01

## 1. Purpose and publication boundary

The public website should explain InvoiceTruth's proposed accounts-payable evidence workflow to wholesalers, distributors, multi-supplier retailers, and their finance/bookkeeping teams. It must remain distinct from the authenticated product: the public root is a separate-origin proposal because the application root currently resolves a session/workspace.

These pages are a content and UX design, not proof that a feature is implemented, a company detail is verified, or a launch decision has been made. Before publication, the product owner must verify every capability against the released product and remove any unavailable item. The current planning source defines V1 scope, V1.5/V2 deferrals and permanent exclusions in the [PRD](../InvoiceTruth_PRD_v1.0.md); its [open decisions](../InvoiceTruth_Open_Decisions.md) leave pricing, launch geography, and other commercial/operational details unresolved.

## 2. Audience and product narrative

### Primary audience

- Owners and finance managers at wholesalers, distributors and multi-supplier product retailers.
- Bookkeepers and accountants reviewing accounts-payable evidence on behalf of those businesses.
- Procurement and receiving users who need narrowly scoped purchasing/delivery tasks, not unrestricted financial data.

### Positioning proposal

**InvoiceTruth organizes supplier-side financial evidence so teams can compare what was ordered, documented as delivered, invoiced and recorded in a bank statement, then investigate differences and retain a review trail.**

Present InvoiceTruth as a complement to an accounting ledger, not a replacement. Explain documentary evidence review; do not promise physical delivery verification, error-free extraction, automatic payment, fraud prevention or guaranteed savings.

## 3. Public information architecture

**Header:** Logo/wordmark (identity pending approval), Product, Features, Industry solutions, Pricing (only when approved), Integrations, Security, About, Contact; primary action is Sign in. Keep navigation shallow and use a compact mobile menu.

**Page hierarchy:**

```text
Home
├── Product overview
├── Features
├── Industry solutions
├── Pricing (content gated on commercial approval)
├── Integrations (show only verified availability)
├── Security (approved claims only)
├── About (verified company details only)
├── Contact (approved contact path only)
└── FAQ

Product access: Sign in -> app /login
                Registration -> app /register only if self-service registration is approved
                Invitation -> app invitation flow
```

Final domain, public routes, and public-to-app origin handoff require product/engineering approval. Do not overload the application `/` route.

## 4. Core page design requirements

| Page | Job and content structure | Primary action | Publication gate |
|---|---|---|---|
| Homepage | Clear value proposition; AP evidence workflow; representative product visual; audiences; capabilities; limitations; trust links | Explore workflow; Sign in | Product claims verified; image reviewed |
| Product overview | Explain one end-to-end supplier AP evidence journey and accounting-system boundary | See features | Workflow and scope verified |
| Features | Group capabilities by workflow stage; explain human review and exceptions | Explore the workflow | Each capability shipped or explicitly marked planned and not sold as available |
| Industry solutions | Focus on wholesale, distribution and multi-supplier retail; map common needs to existing workflow | Contact / learn more | Validate segment examples; no invented customer results |
| Pricing | Approved plans, allowances, overage/usage details, cancellation and tax terms only | Start/contact | Commercial approval of all terms; currently unresolved |
| Integrations | Show actual enabled inputs/providers by category and release; distinguish file import from live sync | View supported inputs | Integration inventory verified; no implied partnerships |
| Security | Plain-language, reviewed privacy/security practices and contact route | Read privacy details / contact | Security, privacy and Legal review of every statement |
| About | Verified mission and company/product background | Contact | Company identity, history and people verified |
| Contact | Approved contact form or published channel; response expectations only if staffed and measured | Send inquiry | Destination, privacy notice, spam controls and ownership operational |
| FAQ | Direct answers about scope, evidence, OCR review, payment execution, integrations and data handling | Explore / contact | Answers consistent with released behavior and policies |
| Sign in | Clear product access entry, approved identity methods, recovery link | Sign in | Auth methods, app origin and support path verified |
| Registration | Only show open registration if policy permits; otherwise explain invitation/request-access route | Create account or request access | Registration policy and organization creation enabled |

The detailed route, content and dependency inventory is in [Marketing Page Inventory](./marketing-page-inventory.md). Homepage modules are specified in [Landing Page Specification](./landing-page-specification.md).

## 5. Visual and interaction direction

- Use the proposed InvoiceTruth design tokens and typography, but do not imply that the high-fidelity product design is an implemented UI.
- Prioritize clear information hierarchy, readable financial examples, generous whitespace, restrained color and one primary CTA per section.
- Use a product workflow diagram or reviewed prototype screenshots instead of decorative analytics. If an interface is not live, label it “Illustrative workflow” or “Product concept”; never present prototype screens as customer evidence.
- Any screenshot or example must use synthetic organizations, people, suppliers, documents, amounts and identifiers. Never use live customer, bank or document data.
- Ensure responsive layout, visible keyboard focus, descriptive link text, alt text, reduced-motion support and WCAG 2.1 AA as a target; do not claim conformance until it has been tested.
- Mobile navigation becomes a labeled menu; CTAs remain reachable without relying on hover or sticky obstruction.
- Use accessible status text alongside color; never imply that “matched” means “paid” or settled.

## 6. Trust, proof and non-claims

### Trust information that may be considered

Publish only substantiated information, with a named owner and current evidence:

- A concise explanation of evidence retention and review behavior, once implemented and verified.
- An approved privacy notice and terms, once Legal approves them.
- An accurate list of supported upload/import methods, once product and release teams verify it.
- A security contact/process only if one is operational.
- Clearly described limits: InvoiceTruth is not a general ledger, payment processor, tax filing tool or physical delivery sensor.

### Do not publish without evidence and approval

- Customer logos, quotes, case studies, usage/adoption or savings outcomes.
- Security certifications, compliance badges, “bank-grade” or “military-grade” language.
- Accuracy, speed, uptime, ROI, fraud reduction or processing-volume guarantees.
- Partnership, marketplace listing, endorsement or integration status not verified by both parties.
- Specific data residency, encryption, retention, zero-retention AI-provider or regulatory-compliance claims as current facts merely because they are PRD requirements.
- Prices, free trials, volume limits, launch dates, service levels, named cloud/OCR vendors or implementation availability while undecided/unverified.

## 7. Responsive layout

| Viewport | Header and navigation | Content behavior |
|---|---|---|
| Desktop >=1200px | Full public nav; compact Sign in and one primary CTA | Multi-column feature sections; restrained max-width; product visual beside hero copy |
| Tablet 768-1199px | Reduced nav or labeled menu; actions remain discoverable | Two-column sections may stack when text or visuals become cramped |
| Narrow <768px | Brand, Menu and Sign in; menu opens a keyboard-accessible drawer | Single column; concise hero; readable screenshots; full-width primary CTA |

Follow [Responsive Breakpoints](./responsive-breakpoints.md) as content-driven starting points. Test zoom, keyboard navigation, long translated text and mobile touch target sizes.

## 8. Footer

Use grouped links: Product, Company, Resources/FAQ, Contact, Sign in, Privacy and Terms. Do not add social accounts, addresses, copyright-owner names, certification logos or support-hour claims until verified. A footer is not a substitute for an accessible consent/privacy experience where legally required.

## 9. Launch checklist

- [ ] Public origin is approved and cannot conflict with application `/`.
- [ ] Product and engineering have verified every current-capability claim against the release.
- [ ] Deferred and unapproved features are removed from available-feature language and CTA flows.
- [ ] Pricing, geography, registration policy, contact operation and legal documents are approved.
- [ ] Security/privacy statements have current evidence and Security/Legal sign-off.
- [ ] No fabricated testimonials, logos, partnerships, certifications, metrics or customer data.
- [ ] Screenshot data is synthetic and prototype/live status is explicit.
- [ ] Responsive, accessibility, link, privacy and sign-in handoff checks pass.

## 10. Related specifications

- [Landing Page Specification](./landing-page-specification.md)
- [Marketing Page Inventory](./marketing-page-inventory.md)
- [Page Inventory](./page-inventory.md)
- [Application Sitemap](./sitemap.md)
- [Responsive Breakpoints](./responsive-breakpoints.md)
- [Color System](./color-system.md)

