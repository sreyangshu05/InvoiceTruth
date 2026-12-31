# InvoiceTruth Landing Page Specification

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-017 - Public Website & Landing Page Design  
**Status:** Proposed homepage; content and launch approval pending  
**Date:** 2026-12-01

## 1. Page purpose

Help a qualified small-business or bookkeeping visitor understand the supplier accounts-payable evidence problem InvoiceTruth is designed to address, how the proposed workflow works, what it does not do, and where to learn more or sign in.

The published page must describe only capabilities available in the release. All copy below is a proposal pending product verification; “designed to” language does not authorize advertising an unavailable feature.

## 2. Audience and message

**Primary:** Wholesalers, distributors and multi-supplier product retailers (5-50 employees), plus their bookkeepers/accountants.  
**Secondary:** Procurement, receiving and finance team members who need clear hand-offs and scoped access.

### Hero copy proposal

**Eyebrow:** Supplier accounts-payable evidence  
**Headline:** Bring the order, delivery evidence, invoice and payment record into one reviewable workflow.  
**Supporting text:** InvoiceTruth is designed to help wholesale and multi-supplier retail teams organize supplier documents, compare related records, investigate differences and keep a traceable review history alongside their existing accounting system.

**Primary CTA:** Explore the workflow  
**Secondary CTA:** Sign in  
**Optional, only when operational:** Request a demo / Contact us

Avoid “automatically verifies every invoice,” “never overpay again,” “guaranteed accurate,” “pays suppliers,” “replaces your accounting software,” or quantified outcome claims.

## 3. Section-by-section specification

| Order | Section | Content and interaction | Visual |
|---|---|---|---|
| 1 | Header | Approved wordmark; Product, Features, Industry solutions, Integrations, Security, About; Pricing only after approval; Contact; Sign in. One primary CTA if a working demo/contact path exists. | Sticky only if it does not obscure content; mobile uses labeled menu and visible Sign in |
| 2 | Hero | Headline, short explanatory copy, Explore workflow CTA and Sign in. State the target AP workflow without promising results or autonomous decisions. | Two-column: copy and a clearly labeled synthetic, illustrative workflow/product screen; no stock “happy customer” image |
| 3 | Problem framing | Explain fragmented supplier POs, delivery records, invoices and bank references as the problem context. Avoid unsupported market statistics or fear-based claims. | Simple evidence fragments converging into a review queue; no fabricated business data |
| 4 | How it works | 1) bring in supported documents/data, 2) extract and review fields, 3) link PO/delivery/invoice evidence, 4) inspect matched or discrepant items, 5) review bank-statement records and export evidence where supported. Explicitly identify human review and release-dependent scope. | Five-step diagram, labels and arrows; semantic status labels, not color alone |
| 5 | Product explanation | Explain that InvoiceTruth organizes evidence and supports accounts-payable reconciliation; it complements rather than replaces the accounting ledger. | Annotated interface image or vector workflow; synthetic data and “Illustrative” label unless screenshot shows released UI |
| 6 | Capability highlights | Documents and versions; OCR-assisted extraction with correction; supplier/PO/invoice evidence links; discrepancy investigation and approvals; bank CSV/OFX import where shipped; audit/export views. Only promote released features. | Three or four restrained cards linking to Features |
| 7 | Audience/use cases | Wholesaler/distributor, multi-supplier retailer, bookkeeping/accounting support. Describe workflow needs, not invented outcomes. | Text-led cards with representative tasks, not fake customer quotes |
| 8 | Boundaries | It is not a general ledger, payment service, tax filing system or physical-delivery sensor. V1 does not include live accounting OAuth sync, direct bank feeds, payment execution, AR/O2C or multi-currency FX. | Compact “Designed for / Not a replacement for” section, easy to scan |
| 9 | Trust and data handling | Link only to approved Privacy and Security pages. Summarize actual, release-verified practices; until then do not list PRD targets as implemented guarantees. | Neutral, text-first links; no certification badges or vendor logos |
| 10 | Closing CTA | Repeat Explore workflow and Sign in; Request a demo only if that process is staffed and functional. | High-contrast section with clear, non-coercive CTA |
| 11 | Footer | Product, FAQ, Contact, Sign in, Privacy and Terms. Company details only when verified. | Grouped links, keyboard visible focus, no invented social/contact details |

## 4. Product screenshot and diagram requirements

- Use synthetic data with conspicuous fictional company/supplier names, documents, amounts and identifiers.
- Do not show actual customer documents, bank statements, emails, addresses, or account balances.
- Label a concept screen “Illustrative product concept” until it matches the released product. Do not use prototype imagery to imply availability.
- Show only a narrow representative workflow; do not visually imply payment execution, a live bank connection, complete physical delivery verification or unshipped integrations.
- Use text labels and safe states. “Matched” is not equivalent to “approved,” “paid” or “settled.”
- Provide alt text that explains the workflow, not every decorative UI pixel. Avoid embedding key product claims only in images.

## 5. Interaction and responsive behavior

- Header links work as standard links; primary CTA routes to a public page, never directly into tenant data.
- “Sign in” opens the approved application origin at `/login`; preserve only a validated safe return path.
- “Register” must not appear as open signup until account-creation policy is approved. Where invitations are the supported entry, explain/request an invitation rather than suggesting public access.
- Mobile page is one column, with short section introductions, readable diagram labels and CTA buttons that fit without horizontal scrolling.
- Support keyboard navigation, skip-to-content, visible focus, reduced motion, meaningful headings and accessible menu behavior.
- Do not use auto-playing video, parallax or animated financial values to communicate the product.

## 6. Content and release gates

Before publication verify the wording and visual flow against:

1. The released feature list and customer permissions.
2. The approved PRD release scope: V1 has an AP evidence-loop focus; V1.5 and V2 items must not be presented as current.
3. Live import formats and supported intake channels.
4. OCR review behavior and how users correct uncertain extraction.
5. Evidence/audit and export behavior.
6. Privacy, security, contact, pricing and registration policies.
7. Any product screen shown.

If a capability is planned but not released, omit it from the “available now” page rather than using a misleading present-tense claim. Product roadmap content may be published only when Product approves explicit roadmap labeling.

## 7. Measurement without overclaiming

Measure page usability through aggregate, privacy-reviewed events such as navigation selection and CTA activation. Do not collect document content, query text, finance values, personal identifiers or sensitive onboarding details for marketing analytics. Do not publish conversion, customer or performance metrics until verified and approved.

## 8. Related specifications

- [Public Website Design](./marketing-website-design.md)
- [Marketing Page Inventory](./marketing-page-inventory.md)
- [Color System](./color-system.md)
- [Typography System](./typography-system.md)
- [Iconography System](./iconography-system.md)
- [Responsive Breakpoints](./responsive-breakpoints.md)

