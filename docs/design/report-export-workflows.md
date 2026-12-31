# InvoiceTruth Report Export Workflows

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-031 - Reporting, Analytics & Business Intelligence Design  
**Status:** Proposed export interaction; types, retention and report scopes require approval  
**Date:** 2026-12-01

## 1. Export principles

An export is a separate, auditable operation over an explicit report, filter set, record/version scope and field set. It is not a screenshot of a chart and must not bypass report permissions. Export is asynchronous where required; a generated file is not permanently available or automatically authorized to every later viewer.

## 2. Request flow

1. **Choose export:** Select an allowlisted format (for example CSV for tabular data, or PDF only for an approved report layout) and current report/view.
2. **Review scope:** Show tenant/entity scope, exact date range and date field, supplier/status/currency filters, selected columns and row count only if safely computable.
3. **Review data meaning:** Display report definition, calculation basis, snapshot/period freshness, source versions or policy, exclusions, currency groups and any estimates/potential exposure.
4. **Review sensitive fields:** List included financial/PII fields, masking, purpose/recipient where required, and explicit omissions. Do not infer export rights from report visibility.
5. **Authorize:** Check `export.create` plus current source row/field permissions and any MFA/purpose approval requirement. Auditors may export only explicitly shared scope; Organization Admin receives only specifically granted export types.
6. **Submit:** Create an idempotent export job bound to requester/grant, tenant/entity, report/filter snapshot and intended scope. Show job ID/status.
7. **Generate:** Recheck source authorization at job execution; produce canonical decimal strings and separate currency codes for machine-readable exports. Include a manifest with scope, generation time, report/calculation/policy version and checksums as approved.
8. **Download:** Reauthorize current membership/grant, resource scope and field access at delivery. Provide an authenticated/short-lived exact export capability; do not expose object keys or durable bearer links.
9. **Expire/revoke:** Clear access on expiry or revocation; follow approved retention/legal-hold policy for object deletion and backup copies.

## 3. Export formats and value semantics

- **CSV:** One row per defined record/measure grain. Use stable headers, canonical decimal text, ISO currency code, explicit date fields and schema/version metadata. Avoid locale-formatted numbers that cannot round-trip.
- **PDF:** Use an approved report template with filters, definitions, as-of time, currency/unit, inclusion/exclusion notes, freshness and accessible table representation where feasible.
- **JSON/other formats:** Only when an approved schema is defined and versioned.
- Never export chart pixels without the underlying accessible table/data when the report is intended for analysis.
- Keep original/source-extracted, normalized, calculated and estimated values distinct.
- Do not combine currencies, convert via implicit FX, round away material precision, or write a missing value as zero.
- Do not label candidates as confirmed, estimates as authoritative, or matched items as paid/settled.

## 4. Export status and recipient experience

Show a durable status page/entry:

| Status | User-facing behavior |
|---|---|
| Queued | Request accepted; generation has not completed |
| Generating | Processing state and safe refresh; no invented completion time |
| Ready | Scope, generated time, expiry and manifest/checksum; download only after current authorization check |
| Failed | Safe error category and correlation ID; indicate whether retry is safe |
| Expired | Package unavailable; offer a new authorized request if permitted |
| Revoked/denied | Access stopped due to grant/membership/resource change; do not reveal restricted contents |
| Partial | State exact missing source/rows and block a complete-report claim; export only if policy permits and prominently labels partiality |

If submission response is uncertain, query job status by idempotency identity before offering resubmission. Notification delivery is not proof the export is ready or accessed.

## 5. Privacy, security and audit

- Authorize every included source row and output field; filter before aggregation, count, chart serialization and file generation.
- Bind job/output to tenant/entity, requester, purpose (where required), grant, filters, report definition and expiration. Recheck at download time.
- Keep files private/encrypted, scope object access to one export, sanitize filenames, and never leak signed URLs/tokens into logs or referrers.
- Exclude unauthorized fields before serialization; Receiver masks prices, invoice totals, unit prices and bank balances. Redact data from notifications.
- Audit request, scope, authorization result, generation, manifest/checksum, download/access, failure, expiry and revocation as policy requires.
- Audit/log identifiers are not access capabilities; raw documents and financial values are not copied into operational logs.
- Export retention and lifetime are policy-controlled and currently unresolved; do not hard-code or promise permanent access. Legal hold/retention controls apply.

## 6. Errors, cancellation and recovery

- Invalid filter/scope: preserve safe selections and explain the exact correction; never silently broaden the export.
- Permission failure: remove unavailable rows/fields from the result scope or deny according to report contract; clearly disclose resulting scope and never claim completeness.
- Stale report/projection: refresh authoritative data or clearly label its timestamp; no stale export presented as current.
- Generation failure: state whether a package exists; retry by safe idempotency status, not duplicate submission.
- Integrity/checksum mismatch: block download/use and route to authorized support; never provide a damaged file as success.
- Cancel request, if supported: report whether queued work stopped; already generated files follow revocation/deletion policy.
- Permission or grant revoked after request: block subsequent access, clear cached package links and audit revocation.

## 7. Related specifications

- [Reporting Design](./reporting-design.md)
- [Analytics Dashboard](./analytics-dashboard.md)
- [EvidenceVault Design](./evidencevault-design.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Authorization Matrix](../architecture/authorization-matrix.md)
- [Document Security Model](../architecture/document-security-model.md)
- [Privacy Architecture](../architecture/privacy-architecture.md)
- [Financial Data Strategy](../architecture/financial-data-strategy.md)
