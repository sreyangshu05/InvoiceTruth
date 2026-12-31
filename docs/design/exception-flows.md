# InvoiceTruth Exception and Recovery Flows

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-005 - Complete User Flow Diagrams  
**Status:** Proposed recovery patterns; release and policy details pending approval  
**Date:** 2026-12-01

## 1. Recovery contract

No critical workflow should end with a silent failure, a false success, or a dead end. Every error state must identify what happened, whether a source or business action was persisted, the safe next action, and whether retry is safe. Show the related document/import/task reference and a sanitized correlation ID where support is needed.

For retryable or consequential requests, use the same idempotency identity when checking/retrying an uncertain outcome. Never ask a user to repeat a financial action merely because the response timed out. Preserve immutable sources and audit history; corrections, reversals, retries and reopenings are new events, not deletion.

## 2. Identity and membership

| Trigger | User-visible result | Safe next action | Must not happen |
|---|---|---|---|
| Invalid, expired or replayed login/recovery/invitation proof | Generic proof error; no account or tenant existence disclosure | Request a fresh proof, restart sign-in or contact the known inviter/admin | Reuse proof, enumerate accounts, or log token/OTP |
| OIDC callback/provider outage | Sign-in not completed; preserve no untrusted session | Retry provider flow or use an approved alternative | Create a partial session or trust an unvalidated callback |
| Organization provisioning/slug conflict | Setup not complete; identify retryable vs. user-correctable error | Choose a new slug, retry idempotently, or contact support with correlation ID | Present partial tenant as active or duplicate Owner membership |
| Invitation recipient mismatch/expired token | Invitation cannot be accepted | Sign in with matching verified contact or ask inviter to resend | Reveal the target tenant to an unauthorized recipient |
| Workspace switch with stale membership | Access denied and previous tenant cache cleared | Choose another authorized workspace or request membership | Render stale cached data while resolving access |
| Session expires during edit/action | Preserve safe draft; reauthenticate | Resume only after fresh authorization and current-version check | Replay a stale approval or mutation automatically |

## 3. Document intake and extraction

```text
Start upload
  -> Validate session, tenant/entity, file type and size
  -> Transfer to private quarantine
  -> Scan, parse, hash and check duplicate
       -> Unsafe/unsupported/corrupt -> quarantine/reject with reason -> safe removal or supported replacement
       -> Exact duplicate -> link existing authorized record -> inspect or cancel
       -> Password-protected -> secure password prompt -> rescan -> continue or remain blocked
       -> Scanner unavailable -> remain quarantined -> retry scan/status or support
       -> Clean, unique -> immutable source registration -> queued extraction
  -> OCR/provider timeout or outage -> retain source, mark retry/manual review -> retry same job or correct manually
  -> Low confidence / ambiguous class -> Needs Review -> classify/inspect/correct or request better evidence
  -> Save correction -> append new version -> update dependent checks -> return to task queue
```

Recovery requirements:

- Show per-file status for multi-file uploads. A partially successful batch must not display an all-success banner.
- Never preview/OCR unsafe quarantined files. A scan timeout is not a clean scan.
- On exact duplicate, respect tenant/entity scope and avoid revealing cross-tenant existence. Do not silently drop a near-duplicate suggestion.
- If OCR fails, retain the accepted original and provide an authorized source preview/manual path; do not claim extraction completed.
- If correction save conflicts with a newer version, retain the edit as a draft, show field-level comparison, and require explicit resubmission.
- The raw uploaded binary remains immutable; a replacement is a new document/version with a link to prior context.

## 4. Reconciliation and financial action

```text
Start reconciliation
  -> Pin source and policy versions
  -> Generate candidates and rule reasons
       -> Exact eligible candidate -> show match decision path
       -> Probable/partial/conflicting/low-confidence -> human review
       -> No candidate / missing evidence -> unmatched exception or evidence request
  -> User decision
       -> Source/policy changed or concurrent decision -> reload/re-run with new version
       -> Reject candidate -> preserve rejection and inspect alternative/unmatched queue
       -> Confirm candidate -> record relationship, not delivery/payment/settlement
  -> Consequential command (allocation/waiver/adjustment)
       -> Recheck permission, SoD, target version and authoritative balances
       -> Commit command and audit atomically, or show failed/not-executed state
  -> Completion -> show reconciliation, approval, fulfillment and settlement separately
```

Recovery requirements:

- Engine/provider failure leaves the run failed/queued with a safe retry and retains input evidence. Never synthesize a matched result.
- Exact amount/name alone cannot bypass a conflicting supplier, date, currency, PO or bank-reference signal.
- If an input or policy changes, mark old projections superseded and start a linked run; do not rewrite previous decisions.
- If a match decision is accepted but allocation fails, report “match recorded; allocation not executed” or equivalent. Do not present invoice as paid.
- V1 short payment remains outstanding/unmatched or an exception. Do not offer unsupported partial allocation; route to investigate/request evidence.
- Over-allocation, currency mismatch, stale balance, or duplicate retry blocks the mutation and returns to the transaction detail for refresh.

## 5. Discrepancy, approval and rejection

- **Missing evidence:** assign an owner, request evidence, keep status `awaiting_evidence`, show due/escalation policy if configured, and return to review when a reply arrives. A supplier reply remains unverified until staff review.
- **Source/extraction error:** link to correction flow; create new extraction version; rerun reconciliation; preserve original discrepancy and link the successor result.
- **Possible duplicate:** compare both records and supporting identifiers; select `not a duplicate`, `void duplicate`, or `recurring/legitimate` only through authorized reasoned disposition. Never auto-merge unrelated records.
- **Approval rejected:** retain approver, time and reason; return discrepancy/workflow to correction or investigation; provide a resubmission path with a changed target version or explicit response.
- **Self-approval/SoD block:** explain that policy prevents the action and route to an eligible distinct approver; reassignment cannot make the requester eligible.
- **Approver inactive/expired:** route to an authorized reassignment/escalation path; expiry is not approval.
- **Concurrent approval:** accept one decision per slot/version; refresh and display authoritative final history; do not double-execute.
- **Approved command fails:** keep the approval decision and show execution failure separately; authorized owner can retry idempotently or resolve the target conflict.
- **Resolution/reopen:** mark resolved only after required owning-module command succeeds; new evidence/reversal reopens by a linked event and new reconciliation, preserving the original case history.

All discrepancy language describes evidence and variance, never presumed intent.

## 6. Integration and export failures

### Integration

1. If provider is unsupported, disabled, unavailable in the tenant's region, or outside current release scope, show the limitation and the approved manual fallback (CSV/PDF/direct upload).
2. If authentication/consent fails or expires, preserve the last successful cursor, mark `reauthentication_required`, notify an authorized administrator with safe details, and stop new sync.
3. If throttled or transiently unavailable, apply bounded backoff and show last success/next retry; do not invite repeated manual starts that duplicate work.
4. If payload/schema or signature validation fails, quarantine the event/import for review; do not apply untrusted content.
5. If disconnect/revoke is requested, stop future sync, revoke tokens where supported, retain accepted financial/evidence history, and show completion or failure.

Never request bank credentials/OTP, scrape private mailboxes or messaging, or treat a webhook as final payment evidence.

### Report/export

- Invalid filter/scope → identify the allowed correction, preserve safe choices, never broaden the requested export silently.
- Export queued → show job status and allow safe refresh. A request timeout triggers status lookup using its idempotency key before any resubmission.
- Export failure → show a sanitized reason, preserve request/audit record and expose retry only where safe.
- Permission/grant revoked or export expired → deny access, clear cached package/link and explain how to request a new authorized export.
- Integrity/hash mismatch → block download/use, alert operations and provide a safe contact path.
- Audit ZIP excludes or masks unauthorized data; manifest and audit history are included only as approved for the role/scope.

## 7. Error-state content checklist

Every exception state should answer:

1. **What happened?** Name the failed step, affected document/row/task, and status.
2. **What persisted?** Distinguish source accepted, job queued, decision recorded, command executed, and unknown outcome.
3. **Is retry safe?** State whether the operation is idempotent and whether to refresh status first.
4. **What can I do now?** Offer an authorized retry, correction, replacement evidence, reassignment, return-to-queue or support route.
5. **What remains unchanged?** Confirm original evidence and prior audit/financial events were not overwritten.
6. **Who can act?** Explain the permission/SoD boundary without exposing restricted data.
7. **How do I get help?** Provide sanitized correlation ID; never ask for secrets or unnecessary financial documents.

## 8. Related documents

- [User Flow Diagrams](./user-flows.md)
- [Flow Diagram Source](./diagrams/user-flows.mmd)
- [Document Ingestion Workflow](../architecture/document-ingestion-workflow.md)
- [Workflow Engine](../architecture/workflow-engine.md)
- [Approval Model](../architecture/approval-model.md)
- [Discrepancy Investigation Workflow](../architecture/investigation-workflow.md)
- [Reconciliation State Machine](../architecture/reconciliation-state-machine.md)
- [Financial Business Rules](../architecture/financial-business-rules.md)
- [Integration Architecture](../architecture/integration-architecture.md)

