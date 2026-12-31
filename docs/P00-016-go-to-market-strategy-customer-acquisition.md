# P00-016 — Go-to-Market Strategy & Customer Acquisition Plan

**Product:** InvoiceTruth  
**Phase:** 00 — Discovery & Architecture  
**Prompt:** P00-016  
**Status:** DRAFT — Pending Stakeholder Review  
**Classification:** Internal — Commercial Strategy  
**Date:** December 2026

---

## 1. Executive Summary

InvoiceTruth is a SaaS monetization and reconciliation infrastructure that helps small businesses gain clarity into every transaction by automatically reconciling purchase orders, invoices, delivery evidence, receipts, customer payments, and bank transactions.

The product addresses a verified operational problem: small businesses cannot reconcile financial documents scattered across disconnected channels (email, messaging apps, paper scans, accounting software, bank portals). The business owner operates with partial information, delayed verification, and no systematic way to detect errors, fraud, or leakage until it is too late.

P00-016 defines the go-to-market strategy — how InvoiceTruth will reach its first paying customers, how it will acquire customers efficiently at SMB price points, and how it will establish initial product-market fit in the Indian small-business segment before expanding to adjacent markets.

This document is a **strategic planning document**, not an implementation specification. It defines what to build, for whom, through which channels, and at what price — leaving tactical execution details to the sales, marketing, and product teams.

---

## 2. Go-to-Market Objectives

The go-to-market strategy is designed to achieve the following objectives in the first 12 months post-MVP launch:

| Objective | Target | Measurement |
|-----------|--------|-------------|
| **First paying customers** | 25–50 paying organizations within 3 months of MVP launch | Onboarded orgs with active subscriptions |
| **Initial revenue run-rate** | ₹15,00,000–₹20,00,000 ARR by end of Year 1 | Monthly Recurring Revenue (MRR) tracked in billing ledger |
| **Customer acquisition cost (CAC)** | < ₹15,000 per paying customer | CAC = Total sales & marketing spend ÷ New customers acquired |
| **Time-to-value (TTFV)** | < 10 minutes from signup to first reconciliation | Measured via product analytics (time from signup to first matched invoice) |
| **Partner channel** | 25–50 active CA/bookkeeper partners by end of Year 1 | Number of active partner accounts referring customers |

---

## 3. Target Customer Segments

InvoiceTruth will not attempt to serve all small businesses equally at launch. The beachhead segment is selected based on pain intensity, willingness to pay, and reachability.

### Primary Beachhead: Professional Services & Trading Organizations (5–50 employees)

| Attribute | Specification |
|-----------|---------------|
| **Industry** | Wholesale distributors, retail traders, procurement-heavy service businesses |
| **Annual turnover** | ₹2 crore – ₹15 crore |
| **Monthly invoice volume** | 150–500 documents (POs, supplier invoices, delivery challans, bank statements) |
| **Current state** | Manual reconciliation in Excel; bookkeeper or owner spends 10–30 hours/month on reconciliation; frequent supplier disputes over short deliveries or price mismatches |
| **Willingness to pay** | ₹1,799–₹3,500/month for reconciliation automation |

### Secondary Segments (V1.5–V2.0)

| Segment | Rationale | Status |
|---------|-----------|--------|
| **Chartered Accountants (CAs)** | Manage books for 20–100+ SMB clients; need multi-entity workspace | **V1.5 channel partner** — not direct end-user target |
| **E-commerce sellers** | High volume, marketplace settlements (Amazon/Flipkart), GST reconciliation | **V2.0** — requires marketplace API integrations not in V1 scope |
| **Construction & Real Estate** | High-value contracts, progress billing, material delivery disputes | **V2.0** — requires industry-specific workflows not in V1 scope |

---

## 4. Value Proposition & Positioning

### 4.1 Core Value Proposition

> **InvoiceTruth** helps small wholesale and retail businesses stop losing money to supplier billing errors, duplicate payments, and missing delivery evidence — by automatically reconciling purchase orders, supplier invoices, delivery challans, and bank payments into one place.

### 4.2 Positioning Statement

> **For** small wholesale and retail business owners and bookkeepers **who** manually reconcile dozens of supplier invoices, delivery challans, and bank payments every month,  
> **InvoiceTruth is** a financial evidence and reconciliation platform  
> **that** automatically reconciles purchase orders, supplier invoices, delivery challans, and bank payments into one place,  
> **unlike** generic accounting software (QuickBooks, TallyPrime, Zoho Books) that manages ledgers but does not detect missing deliveries or duplicate bills,  
> **InvoiceTruth** gives you clarity on every rupee paid and received — before you pay or file taxes.

### 4.3 Key Differentiators

| Dimension | InvoiceTruth | QuickBooks / Zoho Books / TallyPrime | Receipt Capture Tools (Dext etc.) |
|---|---|---|---|
| **Core focus** | Subscription billing & subscription management | SaaS billing system of record | Tokenized payment collection |
| **Usage metering** | Usage metering & quota enforcement | Metering for usage-based SaaS | Not core focus |
| **Invoicing** | InvoiceTruth's own customer invoice generation | SaaS customer invoice generation | Customer invoice generation |
| **Payment collection** | Collecting subscription payments through authorized providers | Checkout | Customer checkout & payment collection |
| **Payment webhooks** | Payment provider webhooks securely | Payment provider webhooks | Payment provider webhooks |
| **Refunds & adjustments** | Refunds, credits & billing adjustments | Refunds, credit notes & billing adjustments | Refunds, credit notes & billing adjustment |
| **Billing ledger** | Internal billing transaction ledger | Internal billing transaction ledger | Internal billing transaction ledger |
| **Customer billing information** | Customer billing dashboard | Customer billing dashboard | Customer billing dashboard |
| **Administrative operations** | AdminControl billing administration workspace | AdminControl billing administration workspace | AdminControl billing administration workspace |
| **Revenue performance** | Revenue analytics & subscription intelligence | Revenue analytics & subscription intelligence | Revenue analytics & subscription intelligence |
| **History preservation** | Preserve complete financial & subscription history | Preserve complete financial & subscription history | Preserve complete financial & subscription history |

---

## 5. Channel Strategy

### 5.1 Primary Channel: Direct Sales & Online (Free Tier Approach)

| Channel | Tactics | Expected Contribution |
|-----------|-----------|---------------------|
| **Website** | Public pricing page, plan comparison, monthly & annual billing selection, feature comparison, included usage, usage limits, pricing details, trial information, FAQ, upgrade calls to action | High |
| **Content marketing** | Plan comparison, feature comparison, included usage, usage limits, pricing details, FAQ | Medium |
| **Direct sales** | Direct outreach to SMBs in target segments | High |
| **Referrals** | Existing customers referring other businesses | Medium |

### 5.2 Secondary Channel: Channel Partners (V1.5+)

| Channel | Tactics | Expected Contribution |
|-----------|-----------|---------------------|
| **CA/Bookkeeper partners** | Referrals from chartered accountants managing multiple SMB clients | High (V1.5+) |
| **Business associations** | Partnerships with trade associations, chambers of commerce | Medium |
| **Accounting software partners** | Integration partners referring customers needing billing | Medium (V1.5+) |

### 5.3 Channel Exclusions (V1)

- **No paid advertising** — too expensive for SMB price points
- **No enterprise sales** — not targeting enterprise contracts in V1
- **No marketplace integrations** — provider abstraction for payment gateways designed but not assumed in V1

---

## 6. Pricing & Packaging for Market Entry

Pricing is **configurable** and not hardcoded. The following is the initial configuration for the MVP launch:

| Tier | Monthly Price (INR) | Included Usage | Target Segment |
|------|---------------------|----------------|----------------|
| **Free** | ₹0 | Limited usage (e.g., 100 documents/month) | Micro-businesses, trial users |
| **Starter** | ₹1,799 | 500 documents/month | Small retailers, single-location businesses |
| **Professional** | ₹3,500/mo | 2,000 documents/month, 5 seats | Growing SMBs, multi-location retail |
| **Business** | ₹11,999/mo | 5,000 documents/month, 20 users | Established SMBs, multi-location |
| **Enterprise** | Custom / negotiated | Unlimited/custom volumes | Large SMBs, enterprise contracts |

**Pricing architecture notes:**
- All pricing is **configurable** — never hardcoded in application logic
- Monthly and annual billing intervals supported (annual typically at ~10× monthly price)
- Per-seat pricing available for plans with seat limits
- Enterprise negotiated prices available for custom contracts

---

## 7. Launch Phases & Rollout Timeline

| Phase | Timeline | Focus | Key Activities |
|-------|----------|-------|-------------|
| **Beta / Pilot** | Months 1–2 | 5–10 paying customers (wholesale/retail) | Manual onboarding, direct feedback, bug fixes |
| **Public Launch (Month 3–4)** | 25–50 paying customers | Public website live, pricing page live, SEO content | 25 paying SMBs, 60% monthly retention |
| **Scale (Month 5–6)** | 50–100 paying customers | Content marketing, CA partnerships, referral program | 50 paying SMBs, LTV:CAC > 3:1 trending |
| **Partner Channel (Month 7–9)** | 100–200 paying customers | CA/bookkeeper partner onboarding, multi-entity workspace | 100 paying SMBs, 25 active CA partners |

---

## 8. Customer Acquisition Channels

| Channel | Tactics | Expected Contribution | Timing |
|-----------|-----------|---------------------|--------|
| **Website** | Public pricing page, plan comparison, monthly & annual billing selection, feature comparison, included usage, usage limits, pricing details, trial information, FAQ, upgrade calls to action | High | Month 1–2 |
| **Content marketing** | Blog posts on subscription billing, usage metering, proration | Medium | Month 2+ |
| **Direct sales** | Direct outreach to SMBs in target segments | High | Month 2+ |
| **Referrals** | Existing customers referring other businesses | Medium | Month 3+ |
| **CA/Accountant Partners** | CA/Bookkeeper partners referring multiple SMB clients | High (V1.5+) | Month 4+ |
| **Paid Search** | Google Ads for "subscription billing", "subscription management", "usage metering" | Medium (tested after organic traction) | Month 4+ |

---

## 9. Success Metrics & KPIs

| Metric | Definition | Target (Month 6) |
|-----------|-----------|------------------|
| **Monthly Recurring Revenue (MRR)** | Total recurring revenue from active subscriptions | ₹1,50,000–₹2,00,000 |
| **Annual Recurring Revenue (ARR)** | MRR × 12 | ₹18,00,000–₹24,00,000 |
| **New Subscriptions** | Count of new paying subscriptions created | 25–50 |
| **Active Subscriptions** | Count of subscriptions in active/trialing status | 50 |
| **Trial Conversions** | % of trial users converting to paid | 25%–40% |
| **Churn** | % of customers cancelling per month | < 5% |
| **Expansion Revenue** | Revenue from upgrades, seat additions | 10%–15% of MRR |
| **CAC** | Total sales & marketing spend ÷ new customers acquired | < ₹15,000 |
| **LTV:CAC Ratio** | Customer Lifetime Value ÷ Customer Acquisition Cost | > 3:1 |
| **Payment Recovery Rate** | % of failed payments recovered through dunning | > 80% |
| **Outstanding Receivables** | Total outstanding invoice amount | < 5% of MRR |

---

## 10. Risks & Mitigations

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **No live payment provider credentials** | Critical | Critical | Configure Razorpay/Stripe/Cashfree/PayPal production credentials |
| **No database-backed integration tests** | Critical | Critical | Set up PostgreSQL test database; write integration tests |
| **Phase 18 notification integration pending** | High | High | Wire invoice/dunning emails via NotificationEventClient |
| **GST/professional tax review not completed** | High | High | Complete GST/professional tax review |
| **No commercial plans loaded** | Medium | High | Obtain approved plans from commercial leadership |
| **OpenAPI documentation issue** | Medium | Medium | Fix pydantic forward-ref issue |

---

## 11. Dependencies & Prerequisites

| Dependency | Owner | Required Before |
|------------|-------|-----------------|
| **P00-015 Future Product Versions & Expansion Roadmap** | Product | Defines which plans & pricing are in-scope for V1 |
| **P00-017 Business Model Monetization Investigation** | Finance/Commercial | Sets final pricing tiers & packaging |
| **P00-018 Risk-Feasibility Assessment** | Product | Validates that target segments have sufficient pain & willingness to pay |
| **P19-001 Repository Audit & Billing Implementation Blueprint** | Product | Confirms billing architecture supports Go-to-Market |
| **P19-003 Pricing & Plans** | Product | Allows commercial changes without rewriting application logic |
| **P19-006 Product & Plan Management** | Product | Allows creating products, plans, activating/deactivating plans |
| **P19-007 Pricing & Price Version Management** | Product | Allows configurable pricing (monthly/annual, currency-specific, per-seat) |
| **P19-011 Subscription Creation & Activation** | Product | Enables free/paid/trial/enterprise subscription creation |
| **P19-031 Payment Provider Adapter Architecture** | Product | Enables provider abstraction for checkout, authorization, capture, recurring payments |
| **P19-034 Payment Webhook Processing** | Product | Enables secure payment webhook processing |
| **P19-037 Customer Billing Dashboard** | Product | Displays current plan, subscription status, billing interval, next renewal date |

---

## 12. Next Steps

1. **Approve go-to-market strategy** — Executive sign-off on target segments (Wholesale/Retail AP) and pricing tiers
2. **Select pilot customers** — Identify 5–10 wholesale/retail organizations for MVP pilot; onboard them manually
3. **Draft go-to-market playbook** — Sales scripts, objection handling, customer onboarding checklist
4. **Build landing page** — Value proposition, pricing table, demo request form; drive traffic via content marketing
5. **Recruit first CA partner** — Identify one accounting firm with 10–20 SMB clients to pilot the partner channel

---

## 13. Next Steps (Immediate)

1. **Review this document** — Executive sign-off on target segments and pricing tiers
2. **Select pilot customers** — Identify 5–10 wholesale/retail organizations for MVP pilot; onboard them manually
3. **Draft go-to-market playbook** — Sales scripts, objection handling, customer onboarding checklist
4. **Build landing page** — Value proposition, pricing table, demo request form; drive traffic via content marketing
5. **Recruit first CA partner** — Identify one accounting firm with 10–20 SMB clients to pilot the partner channel

---

*End of Document P00-016*  
*Go-to-Market Strategy & Customer Acquisition Plan*  
*Date: December 2026*  
*Status: DRAFT — Pending Stakeholder Review*
