"""DiscrepancyIQ API schemas.

P12-036 — API contracts for DiscrepancyIQ module.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

# =============================================================================
# TAXONOMY SCHEMAS
# =============================================================================


class DiscrepancyCategoryBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = None
    parent_category_id: uuid.UUID | None = None
    default_severity: str = Field(
        default="medium", pattern="^(informational|low|medium|high|critical)$"
    )
    requires_investigation: bool = True
    auto_resolve_allowed: bool = False
    financial_impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    sort_order: int = 0
    is_active: bool = True


class DiscrepancyCategoryCreate(DiscrepancyCategoryBase):
    pass


class DiscrepancyCategoryUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    description: str | None = None
    parent_category_id: uuid.UUID | None = None
    default_severity: str | None = Field(None, pattern="^(informational|low|medium|high|critical)$")
    requires_investigation: bool | None = None
    auto_resolve_allowed: bool | None = None
    financial_impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    sort_order: int | None = None
    is_active: bool | None = None


class DiscrepancyCategoryResponse(DiscrepancyCategoryBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    is_system: bool
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DiscrepancyTypeBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = None
    default_severity: str = Field(
        default="medium", pattern="^(informational|low|medium|high|critical)$"
    )
    requires_investigation: bool = True
    typical_detection_method: str | None = Field(
        None, pattern="^(rule_based|statistical|ml|hybrid)$"
    )
    financial_impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    impact_calculation_method: str | None = Field(
        None, pattern="^(absolute_difference|percentage_of_invoice|percentage_of_po|custom)$"
    )
    is_active: bool = True
    sort_order: int = 0


class DiscrepancyTypeCreate(DiscrepancyTypeBase):
    category_id: uuid.UUID


class DiscrepancyTypeUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    description: str | None = None
    default_severity: str | None = Field(None, pattern="^(informational|low|medium|high|critical)$")
    requires_investigation: bool | None = None
    typical_detection_method: str | None = Field(
        None, pattern="^(rule_based|statistical|ml|hybrid)$"
    )
    financial_impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    impact_calculation_method: str | None = Field(
        None, pattern="^(absolute_difference|percentage_of_invoice|percentage_of_po|custom)$"
    )
    is_active: bool | None = None
    sort_order: int | None = None


class DiscrepancyTypeResponse(DiscrepancyTypeBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    category_id: uuid.UUID
    is_system: bool
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# DETECTION RULE SCHEMAS
# =============================================================================


class DetectionRuleBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=64)
    name: str = Field(..., min_length=1, max_length=128)
    description: str | None = None
    discrepancy_type_id: uuid.UUID
    rule_definition: dict[str, Any]
    severity: str = Field(default="medium", pattern="^(informational|low|medium|high|critical)$")
    confidence_weight: Decimal = Field(default=Decimal("1.0"), ge=Decimal("0"), le=Decimal("1"))
    scope_entity_types: list[str] | None = None
    scope_financial_account_ids: list[str] | None = None
    scope_counterparty_entity_ids: list[str] | None = None
    amount_tolerance: Decimal | None = Field(None, ge=0)
    amount_tolerance_percentage: Decimal | None = Field(None, ge=0, le=100)
    date_tolerance_days: int | None = Field(None, ge=0)
    is_active: bool = True
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    run_frequency: str | None = None


class DetectionRuleCreate(DetectionRuleBase):
    pass


class DetectionRuleUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=128)
    description: str | None = None
    rule_definition: dict[str, Any] | None = None
    severity: str | None = Field(None, pattern="^(informational|low|medium|high|critical)$")
    confidence_weight: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    scope_entity_types: list[str] | None = None
    scope_financial_account_ids: list[str] | None = None
    scope_counterparty_entity_ids: list[str] | None = None
    amount_tolerance: Decimal | None = Field(None, ge=0)
    amount_tolerance_percentage: Decimal | None = Field(None, ge=0, le=100)
    date_tolerance_days: int | None = Field(None, ge=0)
    is_active: bool | None = None
    effective_from: datetime | None = None
    effective_to: datetime | None = None
    run_frequency: str | None = None


class DetectionRuleResponse(DetectionRuleBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    version: int
    discrepancy_type_id: uuid.UUID
    is_active: bool
    last_run_at: datetime | None
    next_run_at: datetime | None
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# DETECTION RUN & RESULT SCHEMAS
# =============================================================================


class DetectionRunCreate(BaseModel):
    triggered_by: str = Field(default="manual", pattern="^(scheduled|manual|triggered|retry)$")
    rule_ids: list[uuid.UUID]
    scope_start_date: datetime | None = None
    scope_end_date: datetime | None = None
    scope_entity_types: list[str] | None = None
    scope_counterparty_entity_ids: list[str] | None = None


class DetectionRunResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    run_number: str
    triggered_by: str
    triggered_by_user_id: uuid.UUID | None
    rule_ids: list[str]
    rule_versions: dict[str, int]
    scope_start_date: datetime | None
    scope_end_date: datetime | None
    scope_entity_types: list[str] | None
    scope_counterparty_entity_ids: list[str] | None
    status: str
    started_at: datetime | None
    completed_at: datetime | None
    rules_executed: int
    records_evaluated: int
    findings_generated: int
    errors: list[dict] | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DetectionResultResponse(BaseModel):
    id: uuid.UUID
    detection_run_id: uuid.UUID
    organization_id: uuid.UUID
    detection_rule_id: uuid.UUID
    detection_rule_version: int
    discrepancy_type_id: uuid.UUID
    source_entity_type: str
    source_entity_id: uuid.UUID
    source_entity_type_secondary: str | None
    source_entity_id_secondary: uuid.UUID | None
    is_discrepancy: bool
    confidence: Decimal
    severity: str
    financial_impact_amount: Decimal | None
    financial_impact_currency: str | None
    financial_impact_type: str | None
    rule_evaluation: dict
    evidence_references: list[dict] | None
    anomaly_score: Decimal | None
    anomaly_score_method: str | None
    status: str
    finding_id: uuid.UUID | None
    evaluated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# FINDING SCHEMAS
# =============================================================================


class DiscrepancyFindingBase(BaseModel):
    discrepancy_type_id: uuid.UUID
    discrepancy_category_id: uuid.UUID
    primary_entity_type: str
    primary_entity_id: uuid.UUID
    related_entity_type: str | None = None
    related_entity_id: uuid.UUID | None = None
    detection_run_id: uuid.UUID | None = None
    detection_result_id: uuid.UUID | None = None
    detection_rule_id: uuid.UUID | None = None
    currency: str = "USD"
    impact_amount: Decimal | None = Field(None, ge=0)
    impact_currency: str | None = None
    impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    potential_exposure_amount: Decimal | None = Field(None, ge=0)
    exposure_confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    exposure_calculation_method: str | None = Field(
        None, pattern="^(absolute_difference|percentage_of_invoice|percentage_of_po|custom)$"
    )
    severity: str = Field(default="medium", pattern="^(informational|low|medium|high|critical)$")
    confidence: Decimal = Field(default=Decimal("0"), ge=Decimal("0"), le=Decimal("1"))
    anomaly_score: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    anomaly_score_method: str | None = None
    evidence_summary: str | None = None
    explanation: str | None = None
    ai_explanation: str | None = None


class DiscrepancyFindingCreate(DiscrepancyFindingBase):
    primary_entity_type: str
    primary_entity_id: uuid.UUID


class DiscrepancyFindingUpdate(BaseModel):
    severity: str | None = Field(None, pattern="^(informational|low|medium|high|critical)$")
    confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    status: str | None = Field(
        None,
        pattern="^(detected|pending_review|under_investigation|confirmed|not_a_discrepancy|false_positive|requires_info|action_required|resolved|closed|reopened)$",
    )
    assigned_to_user_id: uuid.UUID | None = None
    resolution_type: str | None = Field(
        None,
        pattern="^(corrected|supplier_clarified|credit_note_issued|refund_requested|allocation_adjusted|escalated|accepted_business_exception|other)$",
    )
    resolution_summary: str | None = None
    evidence_summary: str | None = None
    explanation: str | None = None
    ai_explanation: str | None = None
    impact_amount: Decimal | None = Field(None, ge=0)
    impact_currency: str | None = None
    impact_type: str | None = Field(
        None,
        pattern="^(overbilling|underbilling|duplicate_payment|missing_payment|unallocated|other)$",
    )
    potential_exposure_amount: Decimal | None = Field(None, ge=0)
    exposure_confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    exposure_calculation_method: str | None = Field(
        None, pattern="^(absolute_difference|percentage_of_invoice|percentage_of_po|custom)$"
    )


class DiscrepancyFindingResponse(DiscrepancyFindingBase):
    id: uuid.UUID
    organization_id: uuid.UUID
    finding_number: str
    finding_number_normalized: str
    discrepancy_type_id: uuid.UUID
    discrepancy_category_id: uuid.UUID
    primary_entity_type: str
    primary_entity_id: uuid.UUID
    related_entity_type: str | None
    related_entity_id: uuid.UUID | None
    detection_run_id: uuid.UUID | None
    detection_result_id: uuid.UUID | None
    detection_rule_id: uuid.UUID | None
    status: str
    assigned_to_user_id: uuid.UUID | None
    assigned_at: datetime | None
    detected_at: datetime
    reviewed_at: datetime | None
    confirmed_at: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    resolution_type: str | None
    resolution_summary: str | None
    resolved_by_user_id: uuid.UUID | None
    created_by_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# EVIDENCE SCHEMAS
# =============================================================================


class EvidenceReferenceCreate(BaseModel):
    source_type: str
    source_entity_id: uuid.UUID
    source_entity_type: str
    document_id: uuid.UUID | None = None
    ocr_job_id: uuid.UUID | None = None
    evidence_role: str = Field(..., pattern="^(primary|supporting|contradictory|contextual)$")
    evidence_description: str | None = None
    extracted_amount: Decimal | None = None
    extracted_currency: str | None = None
    extracted_reference: str | None = None
    extraction_confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))


class EvidenceReferenceResponse(EvidenceReferenceCreate):
    id: uuid.UUID
    organization_id: uuid.UUID
    finding_id: uuid.UUID
    evidence_role: str
    verified: bool
    verified_by_user_id: uuid.UUID | None
    verified_at: datetime | None
    added_by_user_id: uuid.UUID | None
    added_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# INVESTIGATION SCHEMAS
# =============================================================================


class InvestigationCaseCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    priority: str = Field(default="normal", pattern="^(low|normal|high|urgent)$")
    case_type: str = Field(
        default="discrepancy", pattern="^(discrepancy|anomaly|fraud_suspected|compliance|other)$"
    )
    finding_ids: list[uuid.UUID] = Field(default_factory=list)
    due_date: datetime | None = None
    assigned_to_user_id: uuid.UUID | None = None
    assigned_team: str | None = None


class InvestigationCaseUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    priority: str | None = Field(None, pattern="^(low|normal|high|urgent)$")
    status: str | None = Field(
        None,
        pattern="^(open|assigned|under_investigation|pending_info|pending_decision|resolved|closed|reopened)$",
    )
    assigned_to_user_id: uuid.UUID | None = None
    assigned_team: str | None = None
    due_date: datetime | None = None
    finding_ids: list[uuid.UUID] | None = None
    resolution: str | None = None


class InvestigationCaseResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    case_number: str
    case_number_normalized: str
    title: str
    description: str | None
    priority: str
    case_type: str
    status: str
    assigned_to_user_id: uuid.UUID | None
    assigned_team: str | None
    assigned_at: datetime | None
    finding_ids: list[str]
    opened_at: datetime
    assigned_at: datetime | None
    investigation_started_at: datetime | None
    due_date: datetime | None
    resolved_at: datetime | None
    closed_at: datetime | None
    resolution: str | None
    resolved_by_user_id: uuid.UUID | None
    created_by_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvestigationTaskCreate(BaseModel):
    case_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=255)
    description: str | None = None
    task_type: str = Field(
        default="review_evidence",
        pattern="^(review_evidence|request_document|contact_supplier|verify_calculation|contact_bank|update_record|request_approval|other)$",
    )
    priority: int = Field(default=0, ge=0)
    due_date: datetime | None = None
    assigned_to_user_id: uuid.UUID | None = None
    evidence_references: list[uuid.UUID] | None = None


class InvestigationTaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=255)
    description: str | None = None
    task_type: str | None = Field(
        None,
        pattern="^(review_evidence|request_document|contact_supplier|verify_calculation|contact_bank|update_record|request_approval|other)$",
    )
    status: str | None = Field(None, pattern="^(pending|in_progress|completed|blocked|cancelled)$")
    priority: int | None = Field(None, ge=0)
    due_date: datetime | None = None
    assigned_to_user_id: uuid.UUID | None = None
    evidence_references: list[uuid.UUID] | None = None
    completion_notes: str | None = None


class InvestigationTaskResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID
    task_number: str
    title: str
    description: str | None
    task_type: str
    status: str
    assigned_to_user_id: uuid.UUID | None
    assigned_at: datetime | None
    priority: int
    due_date: datetime | None
    completed_at: datetime | None
    completed_by_user_id: uuid.UUID | None
    completion_notes: str | None
    evidence_references: list[str] | None
    created_by_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvestigationNoteCreate(BaseModel):
    case_id: uuid.UUID
    task_id: uuid.UUID | None = None
    finding_id: uuid.UUID | None = None
    note_type: str = Field(
        default="observation",
        pattern="^(observation|evidence|analysis|decision|communication|ai_summary)$",
    )
    content: str
    is_ai_generated: bool = False
    ai_model: str | None = None
    ai_prompt: str | None = None
    is_confidential: bool = False
    attachment_ids: list[str] | None = None


class InvestigationNoteResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID
    task_id: uuid.UUID | None
    finding_id: uuid.UUID | None
    note_type: str
    content: str
    is_ai_generated: bool
    ai_model: str | None
    ai_prompt: str | None
    is_confidential: bool
    attachment_ids: list[str] | None
    created_by_user_id: uuid.UUID
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class InvestigationDecisionCreate(BaseModel):
    case_id: uuid.UUID
    finding_id: uuid.UUID | None = None
    decision_type: str = Field(
        ...,
        pattern="^(confirm_discrepancy|dismiss_finding|escalate|request_info|correct_record|request_refund|issue_credit_note|adjust_allocation|contact_supplier|contact_bank|accept_exception|other)$",
    )
    decision: str
    rationale: str | None = None
    requires_action: bool = False
    action_description: str | None = None
    action_due_date: datetime | None = None
    action_assigned_to_user_id: uuid.UUID | None = None


class InvestigationDecisionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID
    finding_id: uuid.UUID | None
    decision_type: str
    decision: str
    rationale: str | None
    decided_by_user_id: uuid.UUID
    decided_at: datetime
    requires_action: bool
    action_description: str | None
    action_due_date: datetime | None
    action_assigned_to_user_id: uuid.UUID | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# CORRECTIVE ACTION & RESOLUTION SCHEMAS
# =============================================================================


class CorrectiveActionCreate(BaseModel):
    case_id: uuid.UUID
    finding_id: uuid.UUID | None = None
    action_type: str = Field(
        ...,
        pattern="^(correct_record|request_document|contact_supplier|request_refund|issue_credit_note|adjust_allocation|update_payment|contact_bank|escalate_external|update_procedure|other)$",
    )
    description: str
    target_entity_type: str | None = None
    target_entity_id: uuid.UUID | None = None
    assigned_to_user_id: uuid.UUID | None = None
    due_date: datetime | None = None


class CorrectiveActionUpdate(BaseModel):
    status: str | None = Field(
        None, pattern="^(pending|in_progress|completed|failed|cancelled|on_hold)$"
    )
    assigned_to_user_id: uuid.UUID | None = None
    due_date: datetime | None = None
    completion_notes: str | None = None
    outcome: str | None = None
    financial_impact_amount: Decimal | None = None
    financial_impact_currency: str | None = None


class CorrectiveActionResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    case_id: uuid.UUID
    finding_id: uuid.UUID | None
    action_id: str
    action_number_normalized: str
    action_type: str
    description: str
    target_entity_type: str | None
    target_entity_id: uuid.UUID | None
    status: str
    assigned_to_user_id: uuid.UUID | None
    assigned_at: datetime | None
    due_date: datetime | None
    completed_at: datetime | None
    completed_by_user_id: uuid.UUID | None
    completion_notes: str | None
    outcome: str | None
    financial_impact_amount: Decimal | None
    financial_impact_currency: str | None
    created_by_user_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ResolutionRecordCreate(BaseModel):
    finding_id: uuid.UUID | None = None
    case_id: uuid.UUID | None = None
    resolution_type: str = Field(
        ...,
        pattern="^(corrected|supplier_clarified|credit_note_issued|refund_requested|allocation_adjusted|escalated|accepted_exception|closed_no_action|other)$",
    )
    resolution_summary: str
    resolved_amount: Decimal | None = None
    resolved_currency: str | None = None
    requires_approval: bool = False


class ResolutionRecordResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    finding_id: uuid.UUID | None
    case_id: uuid.UUID | None
    resolution_type: str
    resolution_summary: str
    resolved_amount: Decimal | None
    resolved_currency: str | None
    resolved_by_user_id: uuid.UUID
    resolved_at: datetime
    requires_approval: bool
    approved_by_user_id: uuid.UUID | None
    approved_at: datetime | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# RISK ASSESSMENT & ANOMALY SCHEMAS
# =============================================================================


class RiskAssessmentCreate(BaseModel):
    finding_id: uuid.UUID | None = None
    case_id: uuid.UUID | None = None
    financial_risk: str = Field(default="low", pattern="^(informational|low|medium|high|critical)$")
    operational_risk: str = Field(
        default="low", pattern="^(informational|low|medium|high|critical)$"
    )
    compliance_risk: str = Field(
        default="low", pattern="^(informational|low|medium|high|critical)$"
    )
    reputational_risk: str = Field(
        default="low", pattern="^(informational|low|medium|high|critical)$"
    )
    overall_risk: str = Field(default="low", pattern="^(informational|low|medium|high|critical)$")
    potential_exposure_amount: Decimal | None = Field(None, ge=0)
    exposure_currency: str | None = None
    exposure_confidence: Decimal | None = Field(None, ge=Decimal("0"), le=Decimal("1"))
    exposure_calculation_method: str | None = None
    exposure_breakdown: dict | None = None
    risk_factors: list[dict] | None = None
    is_recurring: bool = False
    recurrence_count: int = 0


class RiskAssessmentResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    finding_id: uuid.UUID | None
    case_id: uuid.UUID | None
    financial_risk: str
    operational_risk: str
    compliance_risk: str
    reputational_risk: str
    overall_risk: str
    potential_exposure_amount: Decimal | None
    exposure_currency: str | None
    exposure_confidence: Decimal | None
    exposure_calculation_method: str | None
    exposure_breakdown: dict | None
    risk_factors: list[dict] | None
    is_recurring: bool
    recurrence_count: int
    last_recurrence_at: datetime | None
    assessed_by_user_id: uuid.UUID | None
    assessed_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AnomalyScoreResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    entity_type: str
    entity_id: uuid.UUID
    score: Decimal
    method: str
    model_version: str | None
    features: dict
    feature_names: list[str] | None
    baseline_period_start: datetime | None
    baseline_period_end: datetime | None
    baseline_statistics: dict | None
    detection_run_id: uuid.UUID | None
    finding_id: uuid.UUID | None
    calculated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class FalsePositiveRecordCreate(BaseModel):
    detection_result_id: uuid.UUID
    finding_id: uuid.UUID | None = None
    reason: str
    reason_category: str = Field(
        ...,
        pattern="^(business_exception|acceptable_variance|data_quality|legitimate_exception|rule_error|threshold_issue|other)$",
    )
    suggested_threshold_adjustment: Decimal | None = None
    suggested_rule_change: str | None = None


class FalsePositiveRecordResponse(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    detection_result_id: uuid.UUID
    finding_id: uuid.UUID | None
    detection_rule_id: uuid.UUID
    reason: str
    reason_category: str
    decided_by_user_id: uuid.UUID
    decided_at: datetime
    suggested_threshold_adjustment: Decimal | None
    suggested_rule_change: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


# =============================================================================
# DASHBOARD & ANALYTICS SCHEMAS
# =============================================================================


class DiscrepancyDashboardResponse(BaseModel):
    total_open_findings: int
    critical_findings: int
    high_severity_findings: int
    pending_investigations: int
    confirmed_financial_differences: Decimal
    potential_financial_exposure: Decimal
    unresolved_bank_transactions: int
    procurement_discrepancies: int
    delivery_discrepancies: int
    payment_discrepancies: int
    false_positive_rate: Decimal | None
    average_resolution_time_hours: Decimal | None
    recurring_issues_count: int
    findings_by_category: dict[str, int]
    findings_by_severity: dict[str, int]
    findings_by_status: dict[str, int]
    findings_by_detection_method: dict[str, int]

    model_config = ConfigDict(from_attributes=True)


class FindingFilter(BaseModel):
    discrepancy_type_id: uuid.UUID | None = None
    discrepancy_category_id: uuid.UUID | None = None
    severity: str | None = None
    status: str | None = None
    assigned_to_user_id: uuid.UUID | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    supplier_entity_id: uuid.UUID | None = None
    customer_entity_id: uuid.UUID | None = None
    financial_account_id: uuid.UUID | None = None
    min_impact_amount: Decimal | None = None
    max_impact_amount: Decimal | None = None
    detection_method: str | None = None
    has_ai_explanation: bool | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)


class CaseFilter(BaseModel):
    status: str | None = None
    priority: str | None = None
    case_type: str | None = None
    assigned_to_user_id: uuid.UUID | None = None
    start_date: datetime | None = None
    end_date: datetime | None = None
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=50, ge=1, le=200)
