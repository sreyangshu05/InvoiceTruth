# PurchaseVerify Known Limitations

## Overview

Documented limitations, known issues, and planned improvements for the PurchaseVerify module (Phase 09) as of release 0.9.1.

### Resolved in Phase 09 Hardening (2026-12-29)

| Area | Fix Applied | Verification |
| :--- | :--- | :--- |
| **Duplicate detection normalization** | `po_number` and `invoice_number` are now trimmed (`.strip()`) before duplicate checks in `create_purchase_order` and `create_purchase_invoice`, preventing whitespace-bypass duplicates. | `backend/tests/test_purchaseverify_phase09.py` |
| **Due date / payment term sanity check** | `create_purchase_invoice` now rejects `due_date < invoice_date` with HTTP `422`. | `backend/tests/test_purchaseverify_phase09.py` |
| **ISO-4217 currency validation** | `PurchaseOrderCreate.currency` and `PurchaseInvoiceCreate.currency` now enforce `^[A-Za-z]{3}$`. | `backend/tests/test_purchaseverify_phase09.py` |
| **Concurrent edit protection (pessimistic locking)** | `submit_purchase_order` and `decide_finding` now load target rows with `SELECT ... FOR UPDATE` (`with_for_update()`) scoped by `organization_id` and `is_deleted IS FALSE`. | `backend/tests/test_purchaseverify_phase09.py` |
| **Finding resolution consistency** | `decide_finding` now calls `db.flush()` before counting remaining unresolved findings and uses direct `uuid4()` import instead of `__import__("uuid")`. | `backend/tests/test_purchaseverify_phase09.py` |
| **API/Web Security Baseline** | Added `Content-Security-Policy` headers in `api/security.py` and `vercel.json`, and wired `PromptInjectionGuard.sanitize_input` into TruthOCR classification and extraction pipelines. | `backend/tests/test_security_controls_complete.py` |

Items remaining below (e.g., ML matching, multi-currency FX conversion engine, blanket POs, WORM audit storage, database sharding, and native mobile apps) require Phase 10/11 architecture or external infrastructure changes.

---

## Functional Limitations

### Matching Engine

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **No ML-based matching** | Rule-based only; may miss fuzzy matches that ML would catch | Manual review for low-confidence matches | Phase 10: ML matching model |
| **Single-currency matching** | Cannot match invoices in different currency than PO | Convert amounts manually before matching | Multi-currency matching (Phase 10) |
| **No cross-PO invoice splitting** | One invoice spanning multiple POs requires manual split | Create separate invoice records per PO | Invoice splitting UI (Phase 10) |
| **Limited line-item fuzzy matching** | Only exact product code or positional fallback | Manual line matching | Description similarity scoring (Phase 10) |
| **No blanket PO support** | Blanket/release orders not modeled | Use standard POs with quantity releases | Blanket PO model (Phase 10) |

### Verification Engine

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **Static tolerances only** | Cannot set per-supplier or per-category tolerances | Use global tolerances, manual override | Per-supplier tolerance config (Phase 10) |
| **No tax jurisdiction logic** | Tax rules not jurisdiction-aware | Manual tax verification | Tax engine integration (Phase 10) |
| **Limited duplicate detection** | Only exact/near-exact on 4 fields | Manual review | Graph-based duplicate detection (Phase 10) |
| **No automatic credit memo matching** | Credit memos not auto-matched to invoices | Manual matching | Credit memo support (Phase 10) |
| **No payment term verification** | Due dates not verified against terms | Manual check | Payment term validation (Phase 10) |

### Three-Way Matching

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **Receipt required for 3-way** | Cannot do 3-way without goods receipt | Use 2-way matching | Optional receipt matching (Phase 10) |
| **No partial receipt handling** | Full receipt qty expected | Manual adjustment | Partial receipt logic (Phase 10) |
| **No inspection workflow** | Quality inspection not modeled | External process | Inspection workflow (Phase 10) |
| **Serial/batch tracking limited** | Stored but not verified | Manual verification | Serial verification rules (Phase 10) |

### Document Management

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **Single document per invoice** | Cannot attach multiple supporting docs | Use DocumentHub folders | Multi-document support (Phase 10) |
| **No OCR retry UI** | Failed extraction requires API call | Re-extract via API | Retry button in UI (Phase 10) |
| **No document versioning** | Invoice revisions overwrite extraction | Manual archive | Document versioning (Phase 10) |

### Workflow & Approvals

| Limitation | Impact | Workaround | Planned Fix |
|------------|--------|------------|-------------|
| **Linear approval only** | No parallel or conditional approval chains | Use highest threshold | Advanced workflow engine (Phase 10) |
| **No delegation** | Approvers cannot delegate | Manual reassignment | Delegation rules (Phase 10) |
| **No escalation timers** | Stuck approvals require manual follow-up | Manual reminders | SLA/escalation timers (Phase 10) |
| **No mobile approvals** | Approval via web only | Mobile web | Native mobile/app (Phase 11) |

---

## Technical Limitations

### Performance

| Limitation | Current Limit | Impact | Mitigation |
|------------|---------------|--------|------------|
| **Matching latency** | ~100ms per invoice | Batch processing slow | Async processing, caching |
| **Verification latency** | ~200ms per match | High-volume delays | Batch verification job |
| **Database connections** | Pool size 20 | Connection exhaustion under load | Increase pool, read replicas |
| **Index bloat** | Frequent updates on `updated_at` | Degraded query performance | Scheduled `REINDEX` |
| **Audit table growth** | Unbounded | Storage, query slowdown | Partitioning, archiving |

### Scalability

| Limitation | Current Limit | Impact | Mitigation |
|------------|---------------|--------|------------|
| **Single-tenant DB** | All tenants in one DB | Noisy neighbor, blast radius | Multi-tenant sharding (Phase 11) |
| **No horizontal scaling** | Single backend instance | Throughput ceiling | Stateless design, K8s HPA |
| **Synchronous integrations** | DocumentHub/TruthOCR calls block | Cascading failures | Async event-driven (Phase 10) |
| **In-memory caching only** | Redis not fully utilized | Cache misses | Expand Redis usage |

### Data Integrity

| Limitation | Risk | Mitigation |
|------------|------|------------|
| **Deferrable FK constraints** | Temporary FK violations in transaction | Application-level validation |
| **No optimistic locking** | Lost updates on concurrent edits | Pessimistic locking via `SELECT FOR UPDATE` |
| **Soft delete not enforced in all queries** | Accidental hard deletes | Code review, linting rules |
| **No referential integrity on polymorphic FKs** | `entity_id` can reference any entity | Application validation |

---

## Integration Limitations

### DocumentHub

| Limitation | Impact |
|------------|--------|
| No webhook for document updates | Polling required for status changes |
| OCR job status not real-time | UI shows stale status |
| Document deletion not cascaded | Orphaned invoice records |

### TruthOCR

| Limitation | Impact |
|------------|--------|
| No confidence calibration | Thresholds may not generalize |
| Fixed extraction schema | Custom fields not supported |
| No incremental extraction | Full re-extract on any change |

### EntityLink

| Limitation | Impact |
|------------|--------|
| Supplier creation requires approval | Blocks PO creation flow |
| No real-time sync | Supplier changes not immediately visible |
| Merge/split not propagated | Stale supplier references |

---

## UX Limitations

### Procurement Dashboard

| Limitation | Impact |
|------------|--------|
| No real-time updates | Manual refresh required |
| Limited customization | Fixed KPI widgets |
| No export to Excel/PDF | Screenshot only |
| No drill-through from KPI | Separate navigation |

### PO Workspace

| Limitation | Impact |
|------------|--------|
| No inline line editing | Modal for each line |
| No bulk line operations | One-by-one |
| Revision diff not visual | JSON comparison only |

### Invoice Matching Workspace

| Limitation | Impact |
|------------|--------|
| Side-by-side view only for matched lines | Unmatched lines separate |
| No keyboard shortcuts | Mouse-only |
| No split-screen for 3-way | Sequential tabs |

### Discrepancy Workspace

| Limitation | Impact |
|------------|--------|
| No discrepancy aging report | Manual filter |
| Resolution comments not threaded | Flat notes |
| No supplier portal for disputes | Email/phone only |

---

## Security Limitations

| Limitation | Risk | Mitigation |
|------------|------|------------|
| **No field-level encryption** | PII in DB readable by DBA | App-layer encryption (Phase 10) |
| **Audit logs not tamper-proof** | Admin could modify | WORM storage, blockchain anchor (Phase 11) |
| **No data loss prevention** | Sensitive data export | DLP policies (Phase 10) |
| **Session fixation possible** | Token reuse | Rotate tokens on privilege change |
| **No IP allowlisting** | Credential stuffing | WAF rules, rate limiting |

---

## Compliance Limitations

| Standard | Gap | Planned |
|----------|-----|---------|
| **SOX** | No automated control testing | Control testing framework (Phase 10) |
| **GDPR** | Right to erasure not automated | Data deletion API (Phase 10) |
| **PCI DSS** | Not certified | Not in scope (no card data) |
| **ISO 27001** | Risk assessment not automated | GRC integration (Phase 11) |

---

## Platform Limitations

| Area | Limitation |
|------|------------|
| **Browser Support** | Chrome/Edge/Firefox/Safari (last 2 versions). No IE11. |
| **Mobile** | Responsive web only. No native app. |
| **Offline** | No offline capability. Requires network. |
| **Accessibility** | WCAG 2.1 AA partial. Some modals not keyboard accessible. |
| **Localization** | English only. No i18n framework yet. |
| **Time Zones** | UTC storage. User TZ conversion in UI only. |

---

## Deprecated / Removed

| Feature | Status | Replacement |
|---------|--------|-------------|
| N/A | Initial release | N/A |

---

## Migration Notes (from Phase 08)

| Change | Impact |
|--------|--------|
| New `organization_id` on all tables | Requires tenant context |
| `EntityLinkJob` moved to `invoicetruth.db.models` | Import path change |
| RLS policies on EntityLink tables | Cross-tenant queries blocked |

---

## Roadmap: Phase 10 Priorities

1. **ML-based matching** - Reduce manual review by 50%
2. **Multi-currency support** - Global procurement
3. **Advanced workflow engine** - Parallel/conditional approvals
4. **Async event-driven architecture** - Resilience, scalability
5. **Supplier portal** - Self-service discrepancies
6. **Mobile approvals** - Executive on-the-go
7. **Field-level encryption** - Enhanced PII protection
8. **Automated compliance testing** - SOX/GDPR automation

---

## Reporting Issues

Found a limitation not listed here? Report via:
- GitHub Issues: `github.com/invoicetruth/invoicetruth/issues`
- Security: `security@invoicetruth.com`
- Internal: `#purchaseverify-support` Slack channel

---

*Last Updated: 2026-12-29*
*Version: 0.9.1*
*Next Review: 2027-03-08*