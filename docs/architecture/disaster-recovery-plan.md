# InvoiceTruth Disaster Recovery Plan

**Phase:** 01 - System Architecture  
**Prompt:** P01-023 - Scalability, Reliability & Disaster Recovery  
**Status:** Proposed plan for review  
**Date:** 2026-11-30

## 1. Purpose, scope and assumptions

This plan describes recovery of InvoiceTruth after data corruption, application/queue failure, loss of a cloud availability zone, or regional/provider disruption. It is a design baseline, not a tested runbook or a provider commitment. Launch geography, cloud, deployment model, data residency and retention remain unresolved; cross-region replication and failover must not be enabled until approved.

The initial design assumes managed PostgreSQL with high availability and point-in-time recovery, encrypted private object storage with versioning, a managed queue, durable PostgreSQL outbox/job state, managed keys/secrets, and stateless application/worker deployments. Restore the service in the approved region first unless a separate jurisdiction-approved recovery location is selected.

## 2. Recovery objectives

| Service/data class | Proposed objective | Notes |
|---|---|---|
| Core transactional database | RPO <= 15 minutes; RTO <= 4 hours | Aligns with the database architecture proposal. Provider PITR, failover, and staffing must be tested. |
| Original financial evidence | No accepted source object lost; recover exact immutable version and checksum | Confirm object durability/versioning, replication semantics, retention and recovery-tier latency for the selected provider. |
| Audit and financial mutations | Recover to a consistent state with no untracked consequential effects | Reconcile database, audit, outbox/inbox, external provider outcomes and object references; do not infer success from queue delivery. |
| Derived OCR, previews, search/read models | Rebuildable; recovery may lag core service | Reprocess only from original evidence and preserve existing correction/version history. Apply provider cost/rate limits. |
| Queue delivery | Reconstruct pending work from durable job/outbox records and safe replay | Broker messages may be lost, duplicated or delayed during recovery; idempotency is mandatory. |
| Customer-facing service | Target restore within 4 hours for a declared disaster | Objective is provisional and requires timed exercise including identity, DNS/ingress, keys, data, workers, verification and communications. |

RPO and RTO are independent. Meeting database RPO does not prove that object data, keys, audit history, tenant deletion state, or external financial outcomes are consistent.

## 3. Backup and recoverability policy

### PostgreSQL

- Use encrypted managed automated backups with point-in-time recovery and a proposed daily full plus continuous/incremental recovery capability.
- The database architecture proposes 30-90 days of backup retention; choose the period only after jurisdiction, customer contracts, statutory retention, legal hold, privacy deletion and provider cost are resolved.
- Protect backup administration separately from runtime application access. Require MFA/least privilege, audit restore/export actions, and prevent routine production roles from deleting recovery points.
- Back up schema/migration history and required configuration references without placing plaintext secrets in backup artifacts.
- Validate a point-in-time restore in an isolated environment, including tenant row counts, foreign-key/domain invariants, audit append/integrity checks, migration compatibility and deletion/legal-hold enforcement.

### Object storage

- Enable object versioning and approved retention/immutability controls for original evidence. Replicate or back up to another failure domain only after residency and provider terms allow it.
- Retain object version IDs and checksums in database metadata; maintain a manifest of originals and critical exports as appropriate.
- Test restore of originals, not only metadata. Verify SHA-256, page/file counts, tenant namespace and access policy. A database restore must not make a deleted or legally held object accessible unintentionally.
- Define separate lifecycle for quarantine, previews, exports and originals. Temporary files can have shorter lifetimes; immutable originals follow approved retention.

### Other state and recovery material

- Queue state is not the system of record. Preserve PostgreSQL outbox, inbox/dedup and durable job history; re-publish only pending eligible work after reconciliation.
- Preserve infrastructure/application configuration as versioned, access-controlled deployment artifacts. Restore secrets through the managed secrets/KMS service, not by copying plaintext into a runbook.
- Capture provider integration cursors, mappings and consent state as protected application data. Reauthorize expired/revoked connections rather than fabricating tokens.
- Ensure deployment artifacts, migration scripts, DNS/ingress configuration, alerting routes, certificates and staff access procedures are available in the approved recovery environment.

## 4. Recovery scenarios and order

### A. Application release regression

1. Stop or roll back the affected application/API/worker release using the approved release mechanism.
2. Check migration compatibility and current database state; do not run destructive reverse migrations during an incident.
3. Restore compatible application version, pause incompatible workers, and verify core health, tenant authorization, audit writes and queue processing.
4. Reprocess/replay only jobs whose durable state proves they are safe; record incident and release references.

### B. Availability-zone or managed database failover

1. Declare incident; confirm provider failover state and select the authoritative primary endpoint.
2. Pause worker pools that could amplify write pressure; allow only one recovery/failover owner for database changes.
3. Verify database write availability, transaction status, RLS/tenant context, connection pools and audit append.
4. Compare uncertain requests/job state against idempotency and outbox records; return explicit status for unknown outcomes.
5. Resume API, then priority workers in bounded batches; observe lag, error rate and integrity signals.

### C. Logical corruption or accidental deletion

1. Isolate the affected tenant/resource or stop the faulty writer; preserve logs/audit evidence and relevant timestamps.
2. Determine corruption interval and blast radius with the data owner and incident lead.
3. Restore a point-in-time database copy to an isolated environment; do not overwrite production until the recovery point and remediation are validated.
4. Compare affected rows and audit/version history, object checksums, deletion/legal-hold state and downstream effects.
5. Use a reviewed, tenant-scoped repair or controlled cutover; write correction provenance and audit records. Never silently rewrite historical financial records.

### D. Object loss, corruption or accidental overwrite

1. Stop lifecycle/deletion operations affecting the relevant storage area; revoke suspicious access if compromise is suspected.
2. Identify exact object version from durable metadata and checksum; retrieve the immutable version or approved replica.
3. Verify checksum, malware/security state, tenant scope and retention/legal hold before re-enabling retrieval.
4. Rebuild previews and other derivatives from the verified original; never substitute a derivative for the original.
5. Record any unrecoverable document as an explicit evidence-integrity incident and notify affected tenant per approved policy.

### E. Queue, outbox or worker failure

1. Stop uncontrolled retries; preserve queue/DLQ and PostgreSQL job/outbox/inbox state.
2. Restore queue/worker credentials/connectivity and validate a non-financial canary.
3. Compare durable pending jobs with broker messages; republish missing eligible messages from outbox and deduplicate redeliveries.
4. Drain by priority and tenant fairness; review unknown external outcomes before replay.
5. Reconcile job completion with domain records, audit events and follow-on outbox records.

### F. Regional or cloud-provider outage

1. Incident lead assesses provider status, duration, security implications and whether recovery-region use is approved.
2. If no approved recovery region exists, communicate outage and preserve state; do not move sensitive data to an unapproved jurisdiction.
3. If an approved recovery region is configured and tested, activate documented recovery procedures for keys, database, object storage, deployment, DNS/ingress and identity.
4. Restore the database/object state to compatible points; apply deletion/retention overlays and reconcile external effects before opening tenant traffic.
5. Route traffic only after security, authorization, evidence integrity, financial invariants and worker idempotency checks pass.

## 5. Recovery sequence and go-live checks

Order of restoration:

1. Incident command, secure operator access, approved region/account and key/secrets availability.
2. Network, private endpoints, DNS/ingress, certificates and security controls.
3. PostgreSQL restore/failover and schema compatibility.
4. Object storage versions/replicas and checksum verification.
5. Identity/authorization, tenant settings and deletion/legal-hold state.
6. Application/API and read-only health checks.
7. Outbox/queue and worker pools, starting with safe high-priority work.
8. Reconciliation, integration recovery, reports and low-priority bulk work.

Before declaring recovery complete, verify:

- RPO/RTO measured against incident start and approved objective.
- Authentication, tenant isolation, RLS, object authorization, audit append and secret retrieval.
- Database and object manifests; checksums; sample original retrievals; tenant/document references.
- Financial invariants, allocation totals, approval/version state and absence of duplicate domain effects.
- Outbox/inbox/job/queue alignment; DLQ and `outcome_unknown` review.
- Restored deletion tombstones, retention rules and legal holds.
- Customer-facing service and worker health, latency, backlog, monitoring, alert routing and support access.

## 6. Deployment rollback and recovery testing

Use backward-compatible expand-and-contract schema changes. Deploy additive schema first, then compatible application code, backfill in bounded tenant-aware batches, switch behavior, and remove old schema only in a later release after rollback window approval. Roll back application/worker artifacts without assuming schema reversal is safe.

Run at least quarterly recovery exercises as a proposed starting cadence, and after major changes to database, object storage, keys, queue, region or deployment model. Exercise:

- PITR to a selected timestamp and timed service restoration.
- Original object version recovery and checksum verification.
- Queue/outbox replay with duplicate delivery and worker crash fault injection.
- Database failover and connection-pool recovery.
- Tenant deletion/retention/legal-hold behavior after restore.
- Application rollback across an expand-and-contract migration.
- Regional recovery only if a second region has been formally approved and provisioned.

Capture observed RPO/RTO, missing prerequisites, staff actions, data-integrity evidence and corrective owners. An untested backup is not considered a demonstrated recovery capability.

## 7. Roles and communications

| Role | Responsibility |
|---|---|
| Incident commander | Declare severity, coordinate timeline/decisions, approve recovery phase changes and customer updates. |
| Platform recovery lead | Restore compute, database, networking, keys, storage and queue using approved procedures. |
| Data/domain owner | Validate financial invariants, audit state, retention/legal hold and customer data impact. |
| Security/privacy lead | Assess compromise, access revocation, notification and jurisdictional obligations with counsel. |
| Customer communications owner | Provide accurate service status and recovery updates; do not claim data is restored before verification. |

Maintain current provider contacts, on-call routes, escalation criteria and customer communication templates in an approved operational runbook; this architecture document does not contain credentials or provider-specific secret values.

## 8. Related documents

- [Database Architecture](./database-architecture.md)
- [Document Storage Architecture](./document-storage-architecture.md)
- [Queue Architecture](./queue-architecture.md)
- [Background Processing](./background-processing.md)
- [Reliability Strategy](./reliability-strategy.md)
- [Security Architecture](./security-architecture.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)

