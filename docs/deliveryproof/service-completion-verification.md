# Service Completion Verification

## Overview

Service completion verification provides a separate, rigorous workflow for verifying that contracted services were actually performed and accepted — distinct from goods receipt workflows.

**Key Principle**: A provider's claim of work completion ≠ Independent verification ≠ Buyer acceptance

---

## Service Domain Model

### Entity Hierarchy

```
ServiceAgreement (Contract)
    └── ServiceMilestone (Contractual deliverable)
            └── ServiceWorkRecord (Provider's claim)
                    └── ServiceAcceptance (Reviewer's decision)
```

### ServiceAgreement

Represents the service contract — linked to a PO but with service-specific terms.

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `organization_id` | UUID | Tenant (FK → organizations) |
| `purchase_order_id` | UUID | Associated PO (FK → purchase_orders) |
| `supplier_entity_id` | UUID | Service provider (FK → entities) |
| `agreement_number` | String(64) | Contract number |
| `title` | String(255) | Agreement title |
| `service_category` | String(64) | maintenance \| consulting \| software \| cleaning \| inspection \| installation \| other |
| `service_location_id` | UUID | Service location (FK → entity_addresses) |
| `start_date` / `end_date` | DateTime | Contract period |
| `is_recurring` | Boolean | Recurring service flag |
| `recurrence_pattern` | String(64) | daily \| weekly \| monthly \| quarterly \| annually \| custom |
| `recurrence_config` | JSONB | Custom recurrence config |
| `requires_formal_acceptance` | Boolean | Formal acceptance required |
| `acceptance_criteria` | Text | General acceptance criteria |
| `auto_accept_after_days` | Integer | Auto-accept timeout |
| `status` | String(32) | draft \| active \| suspended \| completed \| terminated \| expired |

### ServiceMilestone

Contractual milestone within a service agreement.

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `service_agreement_id` | UUID | Parent agreement (FK → service_agreements) |
| `milestone_number` | String(32) | Sequential identifier |
| `name` | String(255) | Milestone name |
| `expected_deliverables` | JSONB | Array of {name, type, description, acceptance_criteria} |
| `completion_criteria` | Text | What defines completion |
| `planned_start_date` / `planned_end_date` | DateTime | Schedule |
| `actual_start_date` / `actual_end_date` | DateTime | Actual dates |
| `period_start` / `period_end` | DateTime | Service period (recurring) |
| `period_sequence` | Integer | Recurrence sequence (1, 2, 3...) |
| `status` | String(32) | pending \| in_progress \| submitted \| under_review \| accepted \| rejected \| on_hold \| cancelled |
| `requires_acceptance` | Boolean | Acceptance required |
| `acceptance_criteria` | Text | Milestone-specific criteria |
| `auto_accept_after_days` | Integer | Auto-accept timeout |
| `milestone_value` | Numeric(19,4) | Milestone value |
| `billing_trigger` | Boolean | Triggers billing |

### ServiceWorkRecord

Provider's submitted work record — their CLAIM of work performed.

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `service_milestone_id` | UUID | Parent milestone (FK → service_milestones) |
| `service_provider_entity_id` | UUID | Provider entity (FK → entities) |
| `work_reference` | String(128) | Provider's work order/ticket number |
| `work_start_timestamp` / `work_end_timestamp` | DateTime | Work period |
| `personnel` | JSONB | Array of {name, role, hours, employee_id} |
| `total_hours` | Numeric(10,2) | Total hours |
| `work_description` | Text | Work performed description |
| `deliverables_produced` | JSONB | Array of {name, type, reference, location} |
| `completion_statement` | Text | Provider's completion statement |
| `claimed_completion_pct` | Numeric(5,2) | Claimed completion 0-100% |
| `supporting_documents` | JSONB | DocumentHub references |
| `evidence_ocr_job_ids` | JSONB | TruthOCR job IDs |
| `status` | String(32) | draft \| submitted \| under_review \| additional_info_requested \| accepted \| rejected |
| `submitted_by_user_id` | UUID | Submitter (FK → users) |
| `submitted_at` | DateTime | Submission timestamp |

### ServiceAcceptance

Independent acceptance/rejection decision by authorized reviewer.

| Attribute | Type | Description |
|-----------|------|-------------|
| `id` | UUID | Primary key |
| `service_work_record_id` | UUID | Work record (FK → service_work_records) |
| `service_milestone_id` | UUID | Milestone (FK → service_milestones) |
| `acceptance_type` | String(32) | full_acceptance \| partial_acceptance \| conditional_acceptance \| rejection \| revision_required |
| `decision` | String(32) | accepted \| rejected \| conditional \| revision_required |
| `accepted_completion_pct` | Numeric(5,2) | Accepted completion % |
| `accepted_value` | Numeric(19,4) | Accepted billing value |
| `reviewer_user_id` | UUID | Authorized reviewer (FK → users) |
| `reviewed_at` | DateTime | Review timestamp |
| `review_notes` | Text | Reviewer notes |
| `conditions` | JSONB | Conditions for conditional acceptance |
| `revision_requirements` | Text | Required revisions |
| `based_on_evidence_ids` | JSONB | Evidence/inspection IDs |

---

## Service Lifecycle

### ServiceAgreement States

```
draft → active → completed
         → suspended → active
         → terminated
         → expired
```

### ServiceMilestone States

```
pending → in_progress → submitted → under_review → accepted
                    → on_hold → in_progress
                    → rejected → in_progress
                    → cancelled
```

### ServiceWorkRecord States

```
draft → submitted → under_review → accepted
                 → additional_info_requested → submitted
                 → rejected
```

### ServiceAcceptance Decisions

```
accepted | rejected | conditional | revision_required
```
(Final decisions, not transitions)

---

## Business Rules

### Service Agreement Rules

1. **PO Linkage Optional**: Service agreements can exist without PO (standalone contracts)
2. **Recurrence Configuration**: If `is_recurring=true`, `recurrence_pattern` and `recurrence_config` required
3. **Auto-Accept Timeout**: `auto_accept_after_days` triggers automatic acceptance if no review
4. **Billing Triggers**: `billing_trigger=true` milestones trigger invoice generation

### Milestone Rules

1. **Sequential by Default**: Milestones typically sequential, but can run parallel
5. **Recurring Periods**: Each period creates a milestone with `period_sequence`
6. **Acceptance Required**: Default `requires_acceptance=true`, can be disabled
7. **Milestone Value**: Optional financial value for billing

### Work Record Rules

1. **Provider Claim Only**: `ServiceWorkRecord` is a claim, NOT verified completion
2. **Evidence Required**: `supporting_documents` required if `requires_formal_acceptance=true`
3. **Completion Percentage**: `claimed_completion_pct` must be 0-100
4. **Submission Immutable**: Once `submitted`, cannot edit (new record for revisions)

### Acceptance Rules

1. **Independent Decision**: `ServiceAcceptance` separate from provider's claim
2. **Authorization Required**: `reviewer_user_id` must have `delivery.service.accept` capability
3. **Based on Evidence**: `based_on_evidence_ids` references inspections, documents, etc.
4. **Conditional Acceptance**: Requires `conditions` with due dates
5. **Revision Required**: Returns work to `in_progress` with `revision_requirements`

---

## Recurring Service Verification

### Period Tracking

Each recurring period is a separate milestone:

```
Service Agreement: Monthly Maintenance (Jan-Dec 2026)
├── Milestone Seq 1: Jan 2026 (period: 2026-01-01 to 2026-01-31)
├── Milestone Seq 2: Feb 2026 (period: 2026-02-01 to 2026-02-28)
├── Milestone Seq 3: Mar 2026 (period: 2026-03-01 to 2026-03-31)
└── ...
```

### Period Verification

Each period independently verified:

| Period | Work Submitted | Evidence | Accepted | Status |
|--------|----------------|----------|----------|--------|
| Jan 2026 | Yes | Work report, photos | Yes | accepted |
| Feb 2026 | Yes | Work report | No | under_review |
| Mar 2026 | No | — | — | pending |

### Duplicate Prevention

```python
# Unique constraint per period per agreement
UNIQUE(service_agreement_id, period_start, period_end)

# Prevents duplicate claims for same period
```

### Grace Periods

```python
GRACE_PERIOD_DAYS = 5  # Configurable

# Provider can submit up to 5 days after period_end
# Reviewer has auto_accept_after_days to review
```

---

## Service Verification Engine

### Verification Types

| Type | Description |
|------|-------------|
| `service_completion` | Verify single milestone completion |
| `service_period` | Verify recurring period completion |
| `full_service` | Verify all milestones in agreement |

### Verification Checks

| Check | Description | Source |
|-------|-------------|--------|
| Deliverables match | Submitted deliverables match expected | `deliverables_produced` vs `expected_deliverables` |
| Completion criteria met | Work meets `completion_criteria` | `work_description`, `deliverables_produced` |
| Hours/units reported | Hours within expected range | `total_hours` vs planned |
| Evidence sufficiency | Supporting documents provided | `supporting_documents`, `evidence_ocr_job_ids` |
| Timeline compliance | Work within planned dates | `work_start/end` vs `planned_start/end` |
| Personnel authorized | Personnel listed are authorized | `personnel` vs agreement |
| Location correct | Work at correct location | `service_location_id` |

### Verification Outcome

```python
class ServiceVerificationResult:
    milestone_id: UUID
    overall_status: str  # verified | partial | failed | incomplete
    checks: List[VerificationCheck]
    missing_evidence: List[str]
    discrepancies: List[DeliveryDiscrepancy]
    recommended_decision: str  # accept | conditional | reject | request_info
```

---

## API Contracts

### Create Service Agreement

```http
POST /api/v1/delivery/service-agreements
Content-Type: application/json

{
  "purchase_order_id": "uuid",
  "supplier_entity_id": "uuid",
  "agreement_number": "SA-2026-001",
  "title": "Monthly HVAC Maintenance",
  "service_category": "maintenance",
  "service_location_id": "uuid",
  "start_date": "2026-01-01T00:00:00Z",
  "end_date": "2026-12-31T23:59:59Z",
  "is_recurring": true,
  "recurrence_pattern": "monthly",
  "requires_formal_acceptance": true,
  "acceptance_criteria": "All systems operational per maintenance checklist",
  "auto_accept_after_days": 5,
  "milestones": [
    {
      "milestone_number": "1",
      "name": "January Maintenance",
      "planned_start_date": "2026-01-01T00:00:00Z",
      "planned_end_date": "2026-01-31T23:59:59Z",
      "period_start": "2026-01-01T00:00:00Z",
      "period_end": "2026-01-31T23:59:59Z",
      "period_sequence": 1,
      "expected_deliverables": [
        {"name": "Maintenance Checklist", "type": "document", "acceptance_criteria": "All items checked"}
      ],
      "completion_criteria": "All HVAC units inspected and serviced",
      "milestone_value": "5000.00",
      "billing_trigger": true
    }
  ]
}
```

### Submit Service Work

```http
POST /api/v1/delivery/service-work
Content-Type: application/json

{
  "service_milestone_id": "uuid",
  "service_provider_entity_id": "uuid",
  "work_reference": "WO-2026-001",
  "work_start_timestamp": "2026-01-15T08:00:00Z",
  "work_end_timestamp": "2026-01-15T16:00:00Z",
  "personnel": [
    {"name": "John Smith", "role": "HVAC Technician", "hours": 8, "employee_id": "EMP-001"}
  ],
  "total_hours": "8.00",
  "work_description": "Performed monthly preventive maintenance on 5 HVAC units. Cleaned filters, checked refrigerant levels, tested controls.",
  "deliverables_produced": [
    {"name": "Maintenance Checklist", "type": "document", "reference": "doc-uuid-1", "location": "DocumentHub"}
  ],
  "completion_statement": "All 5 units serviced per checklist. Unit 3 filter replaced.",
  "claimed_completion_pct": "100",
  "supporting_documents": ["doc-uuid-1", "doc-uuid-2"],
  "evidence_ocr_job_ids": ["ocr-job-uuid"]
}
```

### Accept Service

```http
POST /api/v1/delivery/service-work/{id}/accept
Content-Type: application/json

{
  "acceptance_type": "full_acceptance",
  "decision": "accepted",
  "accepted_completion_pct": "100",
  "accepted_value": "5000.00",
  "reviewer_user_id": "uuid",
  "review_notes": "All checklist items verified. Unit 3 filter replacement confirmed.",
  "based_on_evidence_ids": ["doc-uuid-1", "doc-uuid-2"]
}
```

### Conditional Acceptance

```http
POST /api/v1/delivery/service-work/{id}/accept
Content-Type: application/json

{
  "acceptance_type": "conditional_acceptance",
  "decision": "conditional",
  "accepted_completion_pct": "90",
  "reviewer_user_id": "uuid",
  "review_notes": "Unit 3 filter not replaced. Accepting with condition.",
  "conditions": [
    {
      "condition": "Replace Unit 3 filter per spec",
      "due_date": "2026-02-15",
      "verification_method": "reinspection",
      "status": "pending"
    }
  ],
  "based_on_evidence_ids": ["doc-uuid-1"]
}
```

### Revision Required

```http
POST /api/v1/delivery/service-work/{id}/accept
Content-Type: application/json

{
  "acceptance_type": "revision_required",
  "decision": "revision_required",
  "reviewer_user_id": "uuid",
  "review_notes": "Maintenance checklist incomplete. Missing Unit 2 readings.",
  "revision_requirements": "Complete all checklist items including Unit 2 pressure readings",
  "based_on_evidence_ids": ["doc-uuid-1"]
}
```

---

## Verification Engine Integration

### Running Verification

```http
POST /api/v1/delivery/verification/run
Content-Type: application/json

{
  "verification_type": "service_completion",
  "purchase_order_id": "uuid",
  "service_agreement_id": "uuid"
}
```

### Verification Results

```json
{
  "data": {
    "verification_job_id": "uuid",
    "service_agreement_id": "uuid",
    "milestones": [
      {
        "milestone_id": "uuid",
        "milestone_number": "1",
        "status": "verified",
        "checks": [
          {"check": "deliverables_match", "passed": true, "details": "Checklist matches expected"},
          {"check": "completion_criteria_met", "passed": true, "details": "All units serviced"},
          {"check": "evidence_sufficiency", "passed": true, "details": "Checklist + photos provided"},
          {"check": "timeline_compliance", "passed": true, "details": "Work within Jan period"}
        ],
        "missing_evidence": [],
        "discrepancies": [],
        "recommended_decision": "accept"
      }
    ],
    "overall_status": "verified"
  }
}
```

---

## Reporting & Metrics

### Service Completion Metrics

| Metric | Formula | Target |
|--------|---------|--------|
| On-Time Completion | accepted on time / total milestones | > 90% |
| First-Time Acceptance | accepted without revision / submitted | > 85% |
| Evidence Completeness | milestones with full evidence / total | 100% |
| Average Review Time | reviewed_at - submitted_at | < 48 hrs |
| Revision Rate | revisions / submissions | < 10% |

### Reports

- **Milestone Tracker**: By agreement, by period, by status
- **Provider Performance**: Acceptance rates, revision rates, on-time delivery
- **Service Aging**: Pending milestones by days overdue
- **Billing Trigger**: Milestones with `billing_trigger=true` awaiting acceptance

---

## Testing Scenarios

1. **One-time service completion**: Submit work → Review → Accept
2. **Recurring service monthly**: 12 periods, each independently verified
3. **Partial completion**: Provider claims 80%, reviewer accepts 80%
4. **Conditional acceptance**: Accept with condition, condition fulfilled
5. **Revision required**: Reviewer rejects, provider resubmits
6. **Missing evidence**: Reviewer requests additional evidence
7. **Auto-accept timeout**: No review within `auto_accept_after_days`
8. **Milestone rejection**: Provider resubmits revised work
9. **Parallel milestones**: Multiple milestones in progress simultaneously
10. **Service without PO**: Standalone service agreement
11. **Multi-year recurring**: Yearly maintenance with quarterly milestones
12. **Provider identity verification**: EntityLink resolution for new provider