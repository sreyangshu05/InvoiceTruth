# InvoiceTruth Marketing Page Inventory

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-017 - Public Website & Landing Page Design  
**Status:** Proposed pages and routes; domain, launch and copy approvals pending  
**Date:** 2026-12-01

## 1. Route and claim conventions

- Public marketing pages are proposed for a separate origin; the application `/` is a session/workspace resolver. Marketing domain and routing ownership are TBD.
- Routes below are candidates, not approved production routes. Application authentication routes live on the application origin.
- **V1 target** describes the PRD's planned MVP scope, not confirmation that the capability has shipped. Advertise as currently available only after release verification.
- **V1.5/V2** items are deferred, not available-now claims. **Unresolved** means the underlying policy or commercial decision is open.
- All images, examples and workflow diagrams use synthetic information. No customer stories, testimonials, partner marks, certifications or metrics are invented.

## 2. Page inventory

| ID | Page | Parent | Candidate route / origin | Access and purpose | Required sections and actions | Content status / guardrail |
|---|---|---|---|---|---|---|
| MKT-01 | Homepage | None | `https://www.<domain>/` (separate origin) | Public; explain target problem, product purpose and next steps | Hero, product explanation, illustrative workflow/screenshots, feature links, use cases, trust links, CTA, footer | Public site/domain not approved. V1-target claims only after release verification. Full spec: [Landing Page Specification](./landing-page-specification.md). |
| MKT-02 | Product overview | MKT-01 | `/product` | Public; explain the supplier AP evidence workflow and product boundary | Workflow stages, human review, evidence relationship, accounting complement, scope limits, CTA | Do not imply automatic correctness, payment execution or physical-delivery sensing. |
| MKT-03 | Features | MKT-02 | `/features` | Public; group verifiable product capabilities | Document intake; OCR-assisted extraction/review; supplier/PO/invoice evidence links; discrepancy/approval workflow; bank CSV/OFX where shipped; audit/export where shipped | V1 target only after verification. Exclude V1.5/V2 from available list. No accuracy or speed guarantees. |
| MKT-04 | Industry solutions | MKT-01 | `/industries` | Public; connect approved target-segment tasks to capabilities | Wholesalers; distributors; multi-supplier retailers; bookkeeper/accountant workflow; supported use cases | These are PRD target segments, not customer endorsements. Avoid vertical-specific features and performance outcomes without evidence. |
| MKT-05 | Pricing | MKT-01 | `/pricing` | Public; explain approved package, limits, billing and terms | Approved plan table, usage basis, included allowances, overage/renewal/cancellation/tax details, CTA | Pricing model D-03 is unresolved. Do not invent amounts, tiers, free plan/trial, allowances or availability. Hide page or show only an approved contact-for-pricing route. |
| MKT-06 | Integrations | MKT-01 | `/integrations` | Public; distinguish supported file/input paths from live system connections | Verified uploads/imports, email forwarding and identity methods if shipped; accounting and bank-feed roadmap clearly separated | V1 uses CSV/PDF fallback; live accounting connectors are V1.5 and consented bank feeds V2. Do not imply an app marketplace or partnership. |
| MKT-07 | Security | MKT-01 | `/security` | Public; describe reviewed privacy/security practices and how to ask questions | Approved identity/access, evidence handling, third-party processing, audit, data/privacy links, contact path | PRD security controls are requirements, not proof of implementation/certification. No SOC 2/ISO badge, “bank-grade,” compliance guarantee, residency or vendor claim without evidence and sign-off. |
| MKT-08 | About | MKT-01 | `/about` | Public; explain verified product mission and company identity | Approved mission, product rationale, verified organization/team details if supplied, contact CTA | Do not fabricate founding story, staff, location, investors, awards or company history. Hide unknown details. |
| MKT-09 | Contact | MKT-01 | `/contact` | Public; provide an operational, privacy-reviewed inquiry path | Approved contact form or published channel, purpose, privacy notice, success/error state | No invented email, phone, postal address, response-time promise or demo availability. Form must have an owner and spam/privacy handling before launch. |
| MKT-10 | FAQ | MKT-01 | `/faq` | Public; resolve scope, workflow and access questions | Product scope, accounting complement, supported inputs, OCR review, payment boundary, physical-delivery limits, integrations, pricing, privacy/contact | Answers must match released capabilities and approved policy; unknown answers say so or link to Contact. |
| MKT-11 | Sign-in entry | Public site header | `https://app.<domain>/login` (application origin; host TBD) | Existing user; safely enter approved authentication flow | Sign in; approved SSO/local methods; recovery; invite link context | `/login` exists in proposed app routes. Never imply a method until enabled. Keep the public and application origins distinct. |
| MKT-12 | Registration entry | Public site header or sign-in | `https://app.<domain>/register` (candidate application route; host TBD) | New user only if public self-service registration is approved | Account creation or invitation/request-access handoff; privacy/terms links | Self-service registration route and policy are not approved by current route inventory. Do not offer open signup by default; invite-only/request-access may be used only if operationally approved. |

## 3. Content matrix by page

### MKT-02 / MKT-03: Product and features

Describe the AP evidence journey as an assistive workflow:

1. Bring in supported supplier documents and structured bank statement data.
2. Extract fields for user review and correction.
3. Link supplier, purchase-order, delivery and invoice evidence where supported.
4. Compare records and route differences for investigation/approval.
5. Review bank-statement matches and export the permitted evidence/audit record.

Do not present all journey stages as a currently released feature unless each stage is verified. Explicitly say the product complements the user's accounting ledger; it is not the ledger, payment rail, tax filing service or proof of physical receipt.

### MKT-04: Industry use cases

| Audience | Grounded workflow need | Avoid claiming |
|---|---|---|
| Wholesalers | Organize supplier PO, invoice, delivery records and bank references for AP review | Guaranteed fewer losses, automatic supplier fraud detection |
| Distributors | Compare supplier invoice line items with available order/delivery evidence | Complete real-world delivery verification or all partial-return workflows |
| Multi-supplier retailers | Review evidence from multiple vendors and investigate exceptions | Inventory/ERP management, multi-entity practice switching or industry rule builder |
| Bookkeepers/accountants | Review client-provided AP evidence and prepare permitted exports | Live accounting sync or cross-entity switcher unless released and approved |

### MKT-06: Integration availability labels

Use distinct labels such as **Available now** (verified in released product), **File-based workflow**, and **Planned** (only with approved roadmap disclosure). A file upload/export is not a live integration.

| Area | Planning baseline | Public treatment |
|---|---|---|
| Document intake | User-initiated upload; inbound email appears in V1 integration requirements | List only channels actually released and operational |
| Bank data | CSV/OFX statement upload is the V1 fallback | Say file import, not direct bank connection; clarify supported formats |
| Identity | Google/Microsoft OIDC appears as a V1 requirement, with local/MFA fallback | List only enabled sign-in options |
| Accounting | Live accounting connectors are V1.5; CSV/PDF fallback for V1 | Do not market as connected/synced today; roadmap only if approved |
| Open-banking/payment feeds | Consent-based feeds are V2 | Exclude from available integrations |
| OCR/AI provider | Provider choice remains an engineering decision | Do not use provider marks, partnership language or transfer guarantees absent approved evidence |

### MKT-07: Security page review framework

Potential content sections: data and document handling, access controls, authentication, third-party processing, retention/deletion, auditability, data location, privacy contact. Each claim requires implementation evidence, a current owner, scope/limitations and Security/Legal review. Until verified, publish approved policy links only; do not convert design requirements into present-tense assurances.

## 4. Shared components and states

- Shared public header with responsive navigation, selected link state and a clear Sign in action.
- Shared footer with Product, FAQ, Contact, Sign in, Privacy and Terms; include only verified company details.
- Page-level title and concise introductory paragraph; descriptive primary CTA and contextual secondary action.
- Screenshot/diagram component carries alternative text, synthetic-data requirement and live-vs-illustrative label.
- Contact and registration forms define loading, validation, success and error states before release; do not silently drop submissions.
- Pricing and Security pages support an intentionally unpublished state until all approval gates pass.
- Cookie/consent behavior, if required by geography and policy, is owned by Privacy/Legal and must be designed before launch rather than added as decorative consent.

## 5. Cross-links and governing documents

- [Public Website Design](./marketing-website-design.md)
- [Landing Page Specification](./landing-page-specification.md)
- [Existing Page Inventory](./page-inventory.md)
- [Application Sitemap](./sitemap.md)
- [Route Hierarchy](./route-hierarchy.md)
- [InvoiceTruth PRD](../InvoiceTruth_PRD_v1.0.md)
- [Open Product Decisions](../InvoiceTruth_Open_Decisions.md)

