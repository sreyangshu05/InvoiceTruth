# P20-005 — Production Risk Assessment & Launch Blocker Register

**Product:** InvoiceTruth  
**Phase:** 20 — Production Launch & Enterprise Readiness  
**Prompt:** P20-005  
**Status:** Complete  
**Scope:** Discovery and risk assessment only — no application code modified

---

## 1. Executive Summary

This document consolidates the existing Phase 00 risk assessment (P00-018) with production-specific risks discovered during the P20-001–P20-004 audits. It identifies **7 critical launch blockers** that must be resolved before InvoiceTruth can be considered production-ready, plus 14 high-severity risks requiring mitigation plans.

**Overall verdict: NOT READY FOR PRODUCTION.** 7 critical blockers must be resolved first.

---

## 2. Scoring Methodology

| Score | Severity | Definition |
|-------|----------|------------|
| 20–25 | Critical 🔴 | Must be resolved before production launch. No workaround acceptable. |
| 12–19 | High 🟠 | Must have mitigation plan before launch; residual risk accepted by CTO. |
| 5–11 | Medium 🟡 | Mitigation recommended before launch; can be accepted with monitoring. |
| 1–4 | Low 🟢 | Acceptable risk; track in backlog. |

**Formula:** Probability (1–5) × Impact (1–5)

---

## 3. Critical Launch Blockers (Score ≥ 20)

These risks must be resolved before InvoiceTruth can serve production traffic. No workaround is acceptable.

| ID | Risk | P | I | Score | Owner | Required Resolution |
|----|------|---|---|-------|-------|---------------------|
| **BL-01** | No live payment provider credentials — all providers disabled by default | 5 | 5 | **25 Critical** | Product/CTO | Configure Razorpay/Stripe/Cashfree/PayPal production credentials; complete webhook signature verification; test end-to-end payment flow in sandbox |
| **BL-02** | No automated database backup or restore procedures | 5 | 5 | **25 Critical** | Infra Lead | Implement automated daily backups with point-in-time recovery (PITR); conduct actual restoration exercise in isolated environment; document RPO/RTO |
| **BL-03** | No disaster recovery plan or RPO/RTO defined | 5 | 5 | **25 Critical** | Infra Lead | Document RPO/RTO targets; create DR runbook; conduct regional failover test |
| **BL-04** | No database-backed integration tests for billing/financial flows | 5 | 4 | **20 Critical** | QA Lead | Set up PostgreSQL test database; write integration tests for subscription lifecycle, invoicing, payments, refunds, webhooks; achieve 100% pass rate |
| **BL-05** | Phase 18 notification integration not wired for billing | 4 | 5 | **20 Critical** | Eng Lead | Wire `NotificationEventClient.publish()` for invoice issuance, payment confirmation, overdue reminders, failed payments, credit notes; test end-to-end email delivery |
| **BL-06** | GST/professional tax review not completed | 4 | 5 | **20 Critical** | Legal/CTO | Engage qualified tax professional to review GSTIN validation, CGST/SGST/IGST logic, place-of-supply rules, tax invoice requirements, credit/debit note handling |
| **BL-07** | No commercial plans/prices loaded (not approved by commercial leadership) | 5 | 4 | **20 Critical** | Commercial Lead | Obtain approved plan/price configuration from commercial leadership; load into billing configuration; verify no hardcoded prices in application logic |

---

## 4. High-Severity Risks (Score 12–19)

| ID | Risk | P | I | Score | Owner | Required Mitigation |
|----|------|---|---|-------|-------|---------------------|
| **HR-01** | No Secret Manager integration — credentials in environment variables | 4 | 4 | **16 High** | Security Lead | Integrate cloud Secret Manager (AWS Secrets Manager/Azure Key Vault/GCP Secret Manager); implement secret rotation; remove all secrets from `.env` files |
| **HR-02** | No rate limiting beyond request size (1 MB) | 4 | 4 | **16 High** | Security Lead | Implement per-endpoint and per-user rate limiting; add WAF or API gateway rate limits; protect OCR and payment endpoints from abuse |
| **HR-03** | No centralized logging, metrics, or alerting | 4 | 4 | **16 High** | SRE Lead | Deploy centralized logging (ELK/Loki); deploy Prometheus + Grafana dashboards; configure alerting for payment webhook failures, queue backlog, database errors |
| **HR-04** | No CD deployment pipeline — CI only | 4 | 4 | **16 High** | DevOps Lead | Implement CD pipeline with staging promotion, smoke tests, production approval gates, rollback strategy |
| **HR-05** | No container security scanning | 4 | 4 | **16 High** | Security Lead | Implement container image scanning in CI; scan base images and application dependencies; enforce vulnerability thresholds |
| **HR-06** | Cloud provider not selected (D-01/D-02 pending) | 4 | 4 | **16 High** | CTO | Select cloud infrastructure provider (AWS/Azure/GCP); define region, instance types, networking |
| **HR-07** | Managed PostgreSQL not provisioned (Multi-AZ/PITR) | 4 | 4 | **16 High** | Infra Lead | Provision managed PostgreSQL with Multi-AZ, automated backups, PITR; test failover |
| **HR-08** | No incident response runbooks | 4 | 4 | **16 High** | Ops Lead | Create runbooks for: payment webhook failure, database outage, tenant data exposure, provider outage, queue failure, security breach |
| **HR-09** | Container images run as root, no resource limits | 4 | 3 | **12 High** | DevOps Lead | Add `USER` directive to Dockerfiles; add CPU/memory limits; add `HEALTHCHECK`; implement multi-stage builds |
| **HR-10** | GST/tax configuration is format-only validation | 3 | 4 | **12 High** | Legal/CTO | Complete professional tax review; implement full GSTIN checksum validation; verify CGST/SGST/IGST place-of-supply logic |
| **HR-11** | OpenAPI docs generation broken (pydantic forward-ref issue) | 3 | 4 | **12 High** | Eng Lead | Fix pydantic v2.12 forward-ref issue with `request: Request` params; restore `/api/openapi.json` generation |
| **HR-12** | Usage event ingestion not implemented in source modules | 3 | 4 | **12 High** | Eng Lead | Wire DocumentHub, TruthOCR to emit `UsageEvent` records with idempotency keys; verify billability flags |
| **HR-13** | Server-side entitlement enforcement not at API points | 3 | 4 | **12 High** | Security Lead | Add entitlement checks to document upload, OCR processing, and reconciliation API endpoints |
| **HR-14** | AdminControl billing routes return stubbed data | 3 | 4 | **12 High** | Eng Lead | Wire AdminControl `BillingAdminService` to real billing service calls; remove hardcoded plan/usage data |

---

## 5. Medium-Severity Risks (Score 5–11)

| ID | Risk | P | I | Score | Owner | Required Mitigation |
|----|------|---|---|-------|-------|---------------------|
| **MR-01** | No dedicated billing worker daemon | 3 | 3 | **9 Medium** | Eng Lead | Evaluate if shared Postgres job queue is sufficient; add dedicated worker if dunning/renewal volume justifies |
| **MR-02** | No dedicated search engine | 3 | 3 | **9 Medium** | Eng Lead | Benchmark PostgreSQL search at 50k docs/tenant; defer dedicated search until needed |
| **MR-03** | No Redis cache | 3 | 3 | **9 Medium** | Eng Lead | Profile application; add Redis only if measured need; never use cache as authorization/financial source |
| **MR-04** | No Kubernetes (by design) | 2 | 4 | **8 Medium** | CTO | Document decision; evaluate managed container runtime (ECS/Fargate/Cloud Run) |
| **MR-05** | `float` columns in analytics (non-financial) | 2 | 3 | **6 Medium** | Eng Lead | Acceptable for telemetry; document as non-authoritative |
| **MR-06** | No container image signing/provenance | 2 | 4 | **8 Medium** | Security Lead | Implement image signing in CI/CD pipeline |
| **MR-07** | No log retention policy | 2 | 4 | **8 Medium** | SRE Lead | Define log retention (90 days application, 1 year audit); implement log rotation |
| **MR-08** | PII redaction in logs not implemented | 2 | 5 | **10 Medium** | Security Lead | Implement PII redaction in structlog; scrub document contents, amounts, narrations from logs |

---

## 6. Existing Risk Assessment Integration (P00-018)

The existing Phase 00 risk assessment (P00-018) identified 41 risks across 5 categories. These remain valid and are summarized below with production-specific additions:

### Technical Risks (from P00-018)
| ID | Risk | Production Relevance |
|----|------|---------------------|
| TR-01 | OCR inaccuracies on varied layouts | Still valid — OCR provider not selected (D-05 pending) |
| TR-02 | Poor-quality documents | Still valid — preprocessing needed |
| TR-03 | Entity matching errors | Still valid — requires human confirmation |
| TR-04 | Incorrect reconciliation decisions | Still valid — progressive trust gate needed |
| TR-05 | Data inconsistencies (floating-point) | **MITIGATED** — Decimal-safe money implemented |
| TR-06 | Duplicate processing | **MITIGATED** — SHA-256 + idempotency keys implemented |
| TR-07 | Integration failures | Still valid — CSV/PDF fallback needed |
| TR-08 | Background job failures | Still valid — circuit breakers + DLQ needed |
| TR-09 | Database bottlenecks | Still valid — needs 50k-doc benchmark |
| TR-10 | OCR vendor dependency | Still valid — adapter pattern implemented |

### Security Risks (from P00-018)
| ID | Risk | Production Relevance |
|----|------|---------------------|
| SR-01 | Cross-tenant data leakage | **MITIGATED** — `organization_id` FK + `_tenant_context()` middleware |
| SR-02 | Unauthorized financial data access | **MITIGATED** — Server-side RBAC + capability checks |
| SR-03 | Document exposure via guessable URLs | Still valid — private buckets + short-lived signed URLs needed |
| SR-04 | Malicious uploads | Still valid — malware scanner needed in production |
| SR-05 | API abuse | Still valid — rate limiting missing |
| SR-06 | Account compromise | Still valid — MFA required for production |
| SR-07 | Insider threats | **MITIGATED** — Append-only audit, WORM blobs, SoD |
| SR-08 | Insecure integrations | **MITIGATED** — HMAC webhook verification, encrypted token vault |
| SR-09 | Data manipulation | **MITIGATED** — Append-only extraction versions + SHA-256 manifest |

### Legal/Regulatory Risks (from P00-018)
| ID | Risk | Production Relevance |
|----|------|---------------------|
| LR-01 | Financial record retention non-compliance | Still valid — 7-8 year retention policy needed |
| LR-02 | Data protection violations (DPDP/GDPR) | Still valid — regional residency + PII scrubbing needed |
| LR-03 | Tax-related record handling liability | Still valid — `Tax-Verified` filter + disclaimer needed |
| LR-04 | Payment data / regulated financial boundary | **MITIGATED** — InvoiceTruth does not initiate payments or hold funds |
| LR-05 | Electronic records admissibility | **MITIGATED** — SHA-256 + UTC timestamps + append-only audit |
| LR-06 | Third-party AI/OCR data processing | Still valid — zero-retention DPAs needed |
| LR-07 | Banking/messaging platform restrictions | **MITIGATED** — User-initiated uploads only |

---

## 7. Objective Production Launch Blockers

The following blockers **must** be resolved before production launch. Each blocker has a clear definition of "done":

| Blocker | Definition of Done |
|---------|-------------------|
| **BL-01** | Payment provider credentials configured; end-to-end payment flow tested in sandbox; webhook signature verification tested with real provider payloads |
| **BL-02** | Automated daily database backups running; restoration exercise completed successfully in isolated environment; RPO/RTO documented |
| **BL-03** | DR runbook created; regional failover test completed; RPO/RTO targets met |
| **BL-04** | PostgreSQL test database configured; integration tests for subscription lifecycle, invoicing, payments, refunds, webhooks written and passing (100%) |
| **BL-05** | Notification event publishing wired for all billing events; end-to-end email delivery tested |
| **BL-06** | Qualified tax professional review completed; GSTIN checksum validation implemented; CGST/SGST/IGST place-of-supply verified |
| **BL-07** | Approved commercial plans/prices loaded into billing configuration; no hardcoded prices in application code |

---

## 8. Risk Owner Assignments

| Risk Area | Owner | Responsibilities |
|-----------|-------|-----------------|
| Payment & Billing | Product/CTO | Provider credentials, webhook verification, end-to-end payment testing |
| Database & Infrastructure | Infra Lead | Backups, DR, Multi-AZ PostgreSQL, container hardening |
| Security | Security Lead | Secret Manager, rate limiting, container scanning, PII redaction |
| QA/Testing | QA Lead | Integration tests, load tests, security tests |
| Legal/Compliance | Legal/CTO | Tax review, data protection, retention policy |
| Operations | Ops Lead | Incident response runbooks, monitoring, alerting |
| Commercial | Commercial Lead | Plan/price approval, GTM strategy |

---

## 9. Risk Trend Monitoring

| Metric | Baseline | Target | Frequency | Owner |
|--------|----------|--------|-----------|-------|
| Open critical blockers | 7 | 0 | Weekly | CTO |
| Open high-severity risks | 14 | ≤3 | Weekly | Security Lead |
| Test coverage (billing) | 63 unit tests | + integration tests | Weekly | QA Lead |
| Mean time to restore (DR test) | Not measured | <4 hours | Quarterly | Infra Lead |
| Payment webhook processing failures | Not measured | <0.1% | Daily | Eng Lead |
| Cross-tenant access attempts | 0 | 0 | Daily | Security Lead |

---

## 10. Launch Decision Gate

| Gate | Criteria | Status |
|------|----------|--------|
| Gate 1: All critical blockers resolved | BL-01 through BL-07 all "Definition of Done" met | ❌ Not met (7/7 open) |
| Gate 2: High-severity risks mitigated | HR-01 through HR-14 all have mitigation plans | ❌ Not met (14/14 open) |
| Gate 3: Integration tests passing | 100% pass rate on billing integration tests | ❌ Not met (0 tests) |
| Gate 4: DR restoration test passed | Successful restoration in isolated environment | ❌ Not met |
| Gate 5: Security review passed | No unmitigated critical/high security findings | ❌ Not met |
| Gate 6: Commercial approval | Plans/prices approved by commercial leadership | ❌ Not met |

**Launch Decision: NOT READY.** All 6 gates are open. InvoiceTruth must not serve production traffic until all critical blockers (BL-01 through BL-07) are resolved.

---

## 11. Deliverables

1. ✅ **Production risk assessment** — Critical and high-severity risks identified and scored
2. ✅ **Launch blocker register** — 7 critical blockers with definitions of done
3. ✅ **Risk owner assignments** — Clear accountability for each risk area
4. ✅ **Risk trend monitoring** — Metrics and frequency for tracking risk reduction
5. ✅ **Launch decision gate** — 6 gate criteria with current status
6. ✅ **Integration with existing P00-018 risk assessment** — 41 existing risks cross-referenced with production-specific additions

**Assessment: InvoiceTruth has 7 critical production blockers and 14 high-severity risks. The system is not ready for production launch until all critical blockers are resolved and all launch decision gates pass.**
