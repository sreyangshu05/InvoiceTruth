# Phase 15 — BusinessPulse: Repository Audit & Implementation Blueprint

## 1. Repository Audit

### 1.1 Authentication & Authorization Infrastructure
**Current State:**
- **User Model**: `User` (id, email, account_status, verification_state, external_identity_issuer/subject)
- **Organization Model**: `Organization` (id, name, slug, status, timezone, default_currency)
- **Membership Model**: `Membership` (user_id, organization_id, role, status)
- **Role Model**: `Role` (name, organization_id, description, is_system)
- **RolePermission Model**: `RolePermission` (role_id, permission)
- **Permissions**: 58+ organization-level permissions defined in `ORGANIZATION_PERMISSIONS`
- **Authorization Service**: `AuthorizationService.has_capability(user_id, organization_id, capability)` checks role permissions via SQL joins
- **Session Management**: `BrowserSession` with CSRF protection, `OidcLoginTransaction`
- **Tenant Context**: `TenantContext` resolves organization membership for requests

### 1.2 Multi-Tenant Organization Architecture
**Current State:**
- Organizations are independent security boundaries
- Membership mediates user-organization access
- Roles are organization-scoped (or system-wide)
- Soft-delete pattern on all mutable tables
- RLS-ready schema with organization_id on all tenant tables

### 1.3 Database Architecture
**Current State:**
- SQLAlchemy 2.0 with async/sync support
- PostgreSQL production / SQLite testing
- Custom types: `JSONBType` (cross-database JSON), `UUIDType` (cross-database UUID)
- Base model with `id` (UUID), `created_at`, `updated_at`, `is_deleted`, `deleted_at`
- Soft-delete pattern with partial unique indexes
- Check constraints for enum-like fields
- Comprehensive indexing strategy

### 1.4 Background Job Processing
**Current State:**
- `Job` table with idempotency keys, payload/result JSONB, retry logic
- `OutboxMessage` / `InboxMessage` for event-driven patterns
- `DeadLetterJob` for failed jobs
- Worker with polling, concurrency control, visibility timeout
- Job handlers registered in `HANDLERS` dict
- Transactional outbox pattern supported

### 1.5 Existing Modules & Financial Data Assets

| Module | Key Financial Entities | Analytics-Relevant Data |
|--------|------------------------|-------------------------|
| **DocumentHub** | `Document` | File metadata, lifecycle status, checksums, categories, upload timestamps |
| **TruthOCR** | `OCRJob`, `StructuredExtraction`, `FieldExtraction`, `ReviewDecision` | Field-level provenance (`FieldProvenance`), extraction confidence, classification, validation results |
| **EntityLink** | `Entity`, `EntityAuditEvent` | Supplier/customer master data, legal names, normalized names, verification status |
| **PurchaseVerify** | `PurchaseRequisition`, `PurchaseOrder`, `PurchaseInvoice`, `POInvoiceMatch`, `VerificationFinding`, `VerificationDecision` | PO value, invoice value, three-way match results, verification findings with evidence, discrepancy amounts |
| **DeliveryProof** | `Shipment`, `GoodsReceipt`, `ServiceAgreement`, `ServiceWorkRecord`, `AcceptanceRecord` | Shipped/received/accepted quantities, delivery discrepancies, on-time delivery, partial deliveries |
| **PayMatch** | `FinancialAccount`, `PaymentObligation`, `PaymentRecord`, `PaymentAllocation`, `BankTransaction`, `TransactionCategory`, `PaymentEvidence` | Payment obligations, actual payments, allocations, bank balances, matching results, settlement records |
| **DiscrepancyIQ** | `DiscrepancyCategory`, `DetectionRule`, `DetectionRun`, `DiscrepancyFinding`, `InvestigationCase`, `EvidenceReference`, `CorrectiveAction`, `ResolutionRecord`, `RiskAssessment`, `AnomalyScore`, `FalsePositiveRecord` | Discrepancy counts by category/severity, financial exposure, investigation duration, resolution outcomes, recurrence |
| **WorkflowFlow** | `WorkflowDefinition`, `WorkflowExecution`, `WorkflowTask`, `ApprovalRequest`, `ApprovalDecision`, `WorkflowEvent` | Workflow execution timestamps, approval durations, escalation frequency, task completion rates |
| **EvidenceVault** | `EvidenceRecord`, `EvidenceVersion`, `EvidenceDerivative`, `EvidenceRelationship`, `AuditEvent`, `AuditChain`, `LegalHold`, `RetentionPolicy`, `EvidenceExport` | Centralized evidence registry, provenance chains, tamper-evident audit trail, retention/legal hold status |

### 1.6 Existing Audit & Evidence Infrastructure

| Audit Table | Scope | Key Features |
|-------------|-------|--------------|
| `DocumentAuditEvent` | Document operations | 18 event types, outcome, correlation_id, reason_code |
| `IdentityAuditEvent` | Identity operations | 14 event types, no credential/contact payload |
| `EntityAuditEvent` | EntityLink operations | Previous/new values, field/identifier/alias/relationship changes |
| `PaymentAuditEvent` | PayMatch operations | 28 event types, entity_type/entity_id, before/after values |
| `DiscrepancyAuditEvent` | DiscrepancyIQ operations | Entity type/entity_id, previous/new values, actor_role |
| `WorkflowAuditEvent` | WorkflowFlow operations | 30 action types, definition/version/execution/task/approval references |
| `AuditEvent` (EvidenceVault) | Centralized audit | All modules, append-only, hash-chained |
| `AuditChain` (EvidenceVault) | Cryptographic chain | Sequence number, previous_hash, current_hash |

### 1.7 Existing Reporting & Dashboard Capabilities
**Current State (Minimal):**
- **Dashboard API** (`/api/v1/organizations/{org_id}/dashboard/`):
  - `GET /summary` — Returns `unavailable` (not implemented)
  - `GET /metrics/documents-received` — Count by period, lifecycle states
  - `GET /metrics/documents-awaiting-processing` — Count of pending documents
  - `GET /activity` — Recent document audit events (limited to DocumentHub)
- **Pydantic Schemas**: `DashboardSummaryResponse`, `DocumentsReceivedMetricResponse`, `DocumentsAwaitingProcessingResponse`, `DashboardActivityResponse`
- **Authorization**: Uses `AuthorizationService.has_capability` with `organization.read` / `document.read`

### 1.8 Missing Business Intelligence Capabilities

1. **No centralized metric definitions** — Metrics calculated ad-hoc in endpoints
2. **No financial analytics** — No revenue, expense, cash position, receivables/payables analytics
3. **No procurement/supplier intelligence** — No PO performance, supplier reliability, price trends
4. **No delivery/operational analytics** — No fulfillment performance, service completion metrics
5. **No payment/reconciliation analytics** — No settlement performance, reconciliation quality
6. **No discrepancy/risk intelligence** — No exposure reporting, investigation performance
7. **No forecasting engine** — No cash flow, receivables/payables, supplier forecasting
8. **No AI-assisted analytics** — No natural language queries, automated narratives
9. **No reporting engine** — No configurable reports, custom report builder, scheduled exports
10. **No visualization components** — No chart library, dashboard widgets
11. **No metric versioning/provenance** — Cannot trace dashboard values to source records
12. **No currency-aware aggregation** — No multi-currency support, exchange rate handling
13. **No analytical data architecture** — Direct transactional queries only, no materialized views
14. **No data quality indicators** — No completeness, freshness, coverage metrics

---

## 2. Analytics Data Availability Assessment

### 2.1 Available Financial Datasets (High Confidence)

| Dataset | Source Module | Key Fields | Reliability |
|---------|---------------|------------|-------------|
| **Purchase Orders** | PurchaseVerify | `total_amount`, `currency`, `status`, `approved_at`, `department`, `supplier_entity_id` | High — authoritative |
| **Purchase Invoices** | PurchaseVerify | `total_amount`, `currency`, `status`, `invoice_date`, `due_date`, `po_id` | High — authoritative |
| **PO-Invoice Matches** | PurchaseVerify | `match_status`, `match_confidence`, `amount_variance`, `quantity_variance` | High — deterministic |
| **Goods Receipts** | DeliveryProof | `received_quantity`, `accepted_quantity`, `rejected_quantity`, `receipt_date` | High — buyer-confirmed |
| **Shipments** | DeliveryProof | `dispatched_quantity`, `dispatch_date`, `expected_delivery_date`, `status` | Medium — carrier-reported |
| **Payment Obligations** | PayMatch | `obligation_amount`, `currency`, `due_date`, `status`, `source_invoice_id` | High — authoritative |
| **Payment Records** | PayMatch | `payment_amount`, `currency`, `payment_date`, `status`, `financial_account_id` | High — authoritative |
| **Payment Allocations** | PayMatch | `allocated_amount`, `obligation_id`, `payment_record_id` | High — deterministic |
| **Bank Transactions** | PayMatch | `transaction_amount`, `currency`, `transaction_date`, `matched_obligation_id` | High — imported statements |
| **Financial Accounts** | PayMatch | `current_balance`, `available_balance`, `currency`, `account_type` | Medium — reconciled |
| **Discrepancy Findings** | DiscrepancyIQ | `severity`, `confidence`, `financial_exposure`, `category`, `status` | High — deterministic + reviewed |
| **Investigation Cases** | DiscrepancyIQ | `opened_at`, `closed_at`, `resolution_outcome`, `potential_exposure` | High — audited |
| **Workflow Executions** | WorkflowFlow | `started_at`, `completed_at`, `status`, `current_step` | High — audited |
| **Approval Requests** | WorkflowFlow | `requested_at`, `decided_at`, `decision`, `strategy` | High — audited |

### 2.2 Available Operational Datasets (Medium Confidence)

| Dataset | Source Module | Key Fields | Reliability |
|---------|---------------|------------|-------------|
| **Documents** | DocumentHub | `category`, `lifecycle_status`, `file_size_bytes`, `created_at` | High |
| **OCR Jobs** | TruthOCR | `status`, `current_stage`, `started_at`, `completed_at` | High |
| **Structured Extractions** | TruthOCR | `extracted_data`, `confidence`, `validation_status` | Medium |
| **Field Extractions** | TruthOCR | `field_name`, `extracted_value`, `confidence`, `provenance` | Medium |
| **Entities** | EntityLink | `legal_name`, `normalized_legal_name`, `verification_status` | High |
| **Evidence Records** | EvidenceVault | `source_module`, `evidence_type`, `category`, `status` | High |

### 2.3 Missing / Insufficient Data for Analytics

| Gap | Impact | Remediation |
|-----|--------|-------------|
| **Customer invoices / receivables** | No revenue analytics | Need sales/invoicing module or AR integration |
| **Historical exchange rates** | No multi-currency aggregation | External rate service or manual input |
| **Budget/plan data** | No variance analysis | Budget module or manual upload |
| **Department/cost center hierarchy** | No org-level drilldown | Extend `Membership`/`Role` or add dimension table |
| **Supplier contract terms** | No SLA-based delivery analysis | Extend `ServiceAgreement` |
| **Product/service catalog** | No price trend analysis | Add `Product`/`Service` dimension |
| **Bank statement completeness** | Cash position gaps | Reconciliation coverage metrics |

---

## 3. BusinessPulse Architecture

### 3.1 Domain Boundaries

| Domain | Responsibility | Key Models |
|--------|----------------|------------|
| **Metric Registry** | Metric definitions, versions, formulas, provenance | `MetricDefinition`, `MetricVersion`, `AnalyticsDimension` |
| **Analytical Engine** | Calculation execution, caching, refresh scheduling | `AnalyticsSnapshot`, `AggregationRecord`, `AnalyticsRefreshJob` |
| **Financial Intelligence** | Revenue, expense, cash, receivables, payables, aging | Derived from PayMatch, PurchaseVerify, DeliveryProof |
| **Procurement Intelligence** | PO performance, supplier metrics, price trends | Derived from PurchaseVerify, DeliveryProof |
| **Operational Intelligence** | Delivery, service, cycle times, bottlenecks | Derived from DeliveryProof, WorkflowFlow, TruthOCR |
| **Payment Intelligence** | Settlement, reconciliation, delays, matching | Derived from PayMatch |
| **Risk & Discrepancy Intelligence** | Exposure, investigations, resolution | Derived from DiscrepancyIQ |
| **Forecasting** | Cash flow, receivables, payables, supplier predictions | `ForecastRecord`, `ForecastModel` |
| **AI Analytics** | Natural language queries, automated narratives | `BusinessInsight`, `InsightQuery` |
| **Reporting** | Report definitions, executions, exports | `ReportDefinition`, `ReportExecution`, `ReportExport` |
| **Dashboards** | Configurable dashboards, widgets, filters | `DashboardConfiguration`, `DashboardWidget` |
| **Data Quality** | Completeness, freshness, coverage indicators | `DataQualityIndicator` |

### 3.2 Architectural Principles

1. **Separation of Concerns** — Analytical services READ from transactional modules; never write back
2. **Metric Definitions as Code** — Every metric has a versioned, auditable definition with formula
3. **Calculation Provenance** — Every dashboard value traces to source records via `AnalyticsSnapshot`
4. **Currency Awareness** — All monetary metrics specify currency treatment; exchange rates explicit
5. **Decimal Safety** — `Numeric(19,4)` for amounts, `Numeric(18,6)` for quantities; never float
6. **Tenant Isolation** — All analytical records scoped to `organization_id` with RLS
7. **Distinguish Actuals vs Estimates** — Forecasts, AI insights, estimates clearly labeled
8. **Data Freshness Transparency** — Every metric displays `as_of`, `period`, `data_coverage`
9. **No Double Counting** — Exposure, allocations, reconciliations use idempotent keys
10. **Access Control at Definition Level** — Metric permissions separate from transactional permissions

### 3.3 Analytical Data Architecture

**Selected Approach: Hybrid — Direct Queries + Scheduled Materialization**

| Strategy | Use Case |
|----------|----------|
| **Direct Transactional Queries** | Ad-hoc dashboards, real-time metrics (< 10k records), drill-downs |
| **Materialized Aggregation Tables** | Executive dashboards, historical trends, large datasets (> 100k records) |
| **Scheduled Refresh Jobs** | Daily/weekly snapshots for trend analysis, period comparisons |
| **Event-Driven Updates** | Critical metrics (cash position, outstanding balances) on transaction events |

**Rationale:**
- Avoids premature data warehouse complexity
- Leverages existing PostgreSQL JSONB, indexing, partitioning
- Transactional consistency for real-time metrics
- Background jobs for heavy aggregations (cash flow, aging, trends)

### 3.4 Module Dependency Map

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                          BUSINESSPULSE CORE                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│  MetricRegistry ← AnalyticsEngine ← SnapshotEngine ← RefreshScheduler       │
│       │               │               │                   │                  │
│       ▼               ▼               ▼                   ▼                  │
│  FinancialIntel  ProcurementIntel  OperationalIntel  PaymentIntel  RiskIntel│
│       │               │               │                   │         │        │
│       ▼               ▼               ▼                   ▼         ▼        │
│  Forecasting ◄──────┴───────────────┴───────────────┴─────────┴───────────┐│
│       │                                                                     ││
│       ▼                                                                     ││
│  AI Analytics (Query Generator, Narrative Builder, Insight Engine)        ││
│       │                                                                     ││
│       ▼                                                                     ││
│  Reporting Engine (ReportDef, Execution, Export, Schedule)                ││
│       │                                                                     ││
│       ▼                                                                     ││
│  Dashboards (Config, Widgets, Filters, Drill-downs, Customization)        ││
└─────────────────────────────────────────────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                    TRANSACTIONAL MODULES (Read-Only)                         │
├─────────────────────────────────────────────────────────────────────────────┤
│  DocumentHub ──→ TruthOCR ──→ EntityLink ──→ PurchaseVerify ──→ DeliveryProof│
│       │              │             │               │               │          │
│       ▼              ▼             ▼               ▼               ▼          │
│   PayMatch ◄───────────────────────┴───────────┬───────────────┘            │
│       │                                        │                             │
│       ▼                                        ▼                             │
│  DiscrepancyIQ ◄────────────────────────────────┘                             │
│       │                                                                    │
│       ▼                                                                    │
│  WorkflowFlow ◄──────────────────────────────────────────────────────────┘  │
│       │                                                                    │
│       ▼                                                                    │
│  EvidenceVault (Centralized evidence registry + tamper-evident audit)      │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 4. Database Implementation Plan

### 4.1 Core Analytical Tables (in dependency order)

| Table | Purpose | Key Columns |
|-------|---------|-------------|
| `metric_definitions` | Central metric catalog | id, organization_id, code, name, description, formula, data_sources, filters, currency_treatment, time_period, inclusion_rules, exclusion_rules, calculation_version, known_limitations, is_active, created_by_user_id |
| `metric_versions` | Version history for metric definitions | id, metric_definition_id, version_number, formula_snapshot, data_sources_snapshot, changed_by_user_id, change_reason, effective_from |
| `analytics_dimensions` | Reusable analytical dimensions | id, organization_id, dimension_type (time, supplier, department, currency, category, entity, account), dimension_key, attributes (JSONB), hierarchy_path |
| `analytics_snapshots` | Point-in-time metric calculations | id, organization_id, metric_definition_id, metric_version_id, period_start, period_end, currency, value, sample_size, data_freshness, calculation_duration_ms, source_query_hash, triggered_by, created_at |
| `aggregation_records` | Pre-computed aggregations for dashboards | id, organization_id, aggregation_type (daily/weekly/monthly/quarterly/annual), dimension_keys (JSONB), metric_values (JSONB), period_start, period_end, currency, record_count, created_at |
| `dashboard_configurations` | User dashboard layouts | id, organization_id, user_id, name, description, layout (JSONB), filters (JSONB), is_default, is_shared, shared_with (JSONB) |
| `dashboard_widgets` | Individual widget definitions | id, dashboard_configuration_id, widget_type (metric, chart, table, kpi, aging, trend), metric_definition_id, visualization_config (JSONB), position, size, filters (JSONB) |
| `report_definitions` | Saved report configurations | id, organization_id, name, description, data_sources (JSONB), dimensions (JSONB), metrics (JSONB), filters (JSONB), grouping (JSONB), sorting (JSONB), created_by_user_id, is_template |
| `report_executions` | Report run history | id, report_definition_id, organization_id, user_id, status, parameters (JSONB), result_summary (JSONB), row_count, execution_duration_ms, error, output_format, started_at, completed_at |
| `report_exports` | Generated export files | id, report_execution_id, file_path, file_size_bytes, checksum_sha256, format (pdf/csv/xlsx), expires_at, download_count, created_at |
| `forecast_records` | Forecast predictions | id, organization_id, forecast_type (cash_flow/receivables/payables/supplier), model_version, period_start, period_end, currency, predicted_value, confidence_interval_lower, confidence_interval_upper, assumptions (JSONB), input_snapshots (JSONB), generated_at |
| `business_insights` | AI-generated insights | id, organization_id, insight_type (trend/anomaly/correlation/recommendation), title, narrative, supporting_metrics (JSONB), evidence_records (JSONB), confidence_score, is_user_reviewed, reviewed_by_user_id, created_at |
| `insight_queries` | Natural language query history | id, organization_id, user_id, query_text, generated_sql (JSONB), executed_sql (JSONB), result_summary (JSONB), execution_duration_ms, error, created_at |
| `data_quality_indicators` | Completeness, freshness, coverage | id, organization_id, data_source, metric_definition_id, dimension_keys (JSONB), completeness_pct, freshness_hours, sample_size, total_expected, last_refresh_at, issues (JSONB) |
| `analytics_refresh_jobs` | Scheduled aggregation jobs | id, organization_id, job_type (aggregation/snapshot/forecast/quality), schedule (cron), target_metrics (JSONB), last_run_at, next_run_at, last_status, last_error, is_active |

### 4.2 Index Strategy
- **Tenant-scoped**: `organization_id` + period composites on all analytical tables
- **Metric lookups**: `metric_definition_id` + `period_start`/`period_end`
- **Dashboard queries**: `dashboard_configuration_id` + `widget_type`
- **Report queries**: `report_definition_id` + `status`
- **Forecast queries**: `forecast_type` + `period_start`/`period_end`
- **Snapshot queries**: `metric_definition_id` + `period_start` + `currency`
- **Aggregation queries**: `aggregation_type` + `period_start` + dimension hashes

### 4.3 Constraints
- Check constraints for enum-like fields (widget_type, aggregation_type, forecast_type, insight_type)
- Unique constraints for idempotency keys (dashboard user+name, report user+name)
- Foreign keys with appropriate CASCADE/RESTRICT/SET NULL
- Partial unique indexes for soft-delete patterns
- JSONB schema validation via check constraints where practical

---

## 5. API Implementation Plan

### 5.1 Route Structure
```
/api/v1/organizations/{organization_id}/businesspulse/
├── metrics/
│   ├── GET    /definitions                    # List metric definitions
│   ├── POST   /definitions                    # Create metric definition (admin)
│   ├── GET    /definitions/{metric_id}        # Get metric definition
│   ├── PATCH  /definitions/{metric_id}        # Update metric definition (admin)
│   ├── GET    /definitions/{metric_id}/versions  # List versions
│   ├── GET    /snapshots                      # Query metric snapshots
│   ├── POST   /snapshots/refresh              # Trigger manual refresh
│   └── GET    /{metric_id}/snapshots          # Get snapshots for metric
├── dimensions/
│   ├── GET    /                               # List analytical dimensions
│   ├── POST   /                               # Create dimension
│   └── GET    /{dimension_id}                 # Get dimension details
├── financial/
│   ├── GET    /revenue                        # Revenue analytics (P15-007)
│   ├── GET    /expenses                       # Expense analytics (P15-008)
│   ├── GET    /cash-position                  # Cash position (P15-009)
│   ├── GET    /receivables                    # Outstanding receivables (P15-010)
│   ├── GET    /payables                       # Outstanding payables (P15-010)
│   ├── GET    /cash-flow                      # Cash flow analysis (P15-011)
│   └── GET    /period-comparison              # Period comparison (P15-012)
├── procurement/
│   ├── GET    /performance                    # Procurement performance (P15-013)
│   ├── GET    /suppliers                      # Supplier performance (P15-014)
│   ├── GET    /supplier-concentration         # Concentration analysis (P15-015)
│   ├── GET    /price-trends                   # Price trends (P15-016)
│   └── GET    /cycle-times                    # Cycle times (P15-017)
├── delivery/
│   ├── GET    /performance                    # Delivery performance (P15-018)
│   ├── GET    /supplier-reliability           # Supplier reliability (P15-019)
│   ├── GET    /service-completion             # Service completion (P15-020)
│   └── GET    /bottlenecks                    # Operational bottlenecks (P15-021)
├── payments/
│   ├── GET    /performance                    # Payment performance (P15-022)
│   ├── GET    /delays                         # Payment delays (P15-023)
│   ├── GET    /reconciliation                 # Reconciliation performance (P15-024)
│   └── GET    /reconciliation-quality         # Reconciliation quality (P15-025)
├── discrepancies/
│   ├── GET    /analytics                      # Discrepancy analytics (P15-026)
│   ├── GET    /exposure                       # Financial exposure (P15-027)
│   ├── GET    /investigations                 # Investigation performance (P15-028)
│   └── GET    /risk-indicators                # Risk indicators (P15-029)
├── forecasting/
│   ├── GET    /readiness                      # Forecasting readiness (P15-030)
│   ├── GET    /cash-flow                      # Cash flow forecasts (P15-031)
│   ├── GET    /receivables-payables           # AR/AP forecasts (P15-032)
│   ├── GET    /supplier-performance           # Supplier forecasts (P15-033)
│   ├── POST   /ai-query                       # AI natural language query (P15-034)
│   └── GET    /executive-summary              # AI executive summary (P15-035)
├── reports/
│   ├── GET    /definitions                    # List report definitions
│   ├── POST   /definitions                    # Create report definition
│   ├── GET    /definitions/{report_id}        # Get report definition
│   ├── PATCH  /definitions/{report_id}        # Update report definition
│   ├── POST   /definitions/{report_id}/execute  # Execute report
│   ├── GET    /executions                     # List executions
│   ├── GET    /executions/{execution_id}      # Get execution result
│   ├── GET    /executions/{execution_id}/export  # Download export
│   └── POST   /definitions/{report_id}/schedule  # Schedule report
├── dashboards/
│   ├── GET    /configurations                 # List dashboard configs
│   ├── POST   /configurations                 # Create dashboard config
│   ├── GET    /configurations/{config_id}     # Get dashboard config
│   ├── PATCH  /configurations/{config_id}     # Update dashboard config
│   ├── DELETE /configurations/{config_id}     # Delete dashboard config
│   ├── GET    /configurations/{config_id}/widgets  # Get widgets
│   ├── POST   /configurations/{config_id}/widgets  # Add widget
│   ├── PATCH  /widgets/{widget_id}            # Update widget
│   └── DELETE /widgets/{widget_id}            # Remove widget
├── data-quality/
│   ├── GET    /indicators                     # Data quality indicators
│   └── POST   /refresh                        # Trigger quality check
└── refresh-jobs/
    ├── GET    /                               # List refresh jobs
    ├── POST   /                               # Create refresh job
    ├── PATCH  /{job_id}                       # Update job schedule
    └── POST   /{job_id}/trigger               # Manual trigger
```

---

## 6. Security Requirements

### 6.1 Authorization Matrix

| Resource | Read | Create | Update | Delete | Execute/Export |
|----------|------|--------|--------|--------|----------------|
| MetricDefinition | analytics.metric.read | analytics.metric.manage | analytics.metric.manage | analytics.metric.manage | — |
| MetricSnapshot | analytics.metric.read | — | — | — | analytics.metric.export |
| DashboardConfig | analytics.dashboard.read | analytics.dashboard.manage | analytics.dashboard.manage | analytics.dashboard.manage | analytics.dashboard.export |
| DashboardWidget | analytics.dashboard.read | analytics.dashboard.manage | analytics.dashboard.manage | analytics.dashboard.manage | — |
| ReportDefinition | analytics.report.read | analytics.report.manage | analytics.report.manage | analytics.report.manage | analytics.report.export |
| ReportExecution | analytics.report.read | analytics.report.execute | — | — | analytics.report.export |
| ForecastRecord | analytics.forecast.read | analytics.forecast.manage | — | — | analytics.forecast.export |
| BusinessInsight | analytics.insight.read | analytics.insight.manage | analytics.insight.review | — | — |
| InsightQuery | analytics.insight.query | analytics.insight.query | — | — | — |

### 6.2 Audit Requirements
- All metric definition changes audited
- All report executions audited
- All export actions audited with manifest
- All forecast generations audited
- All AI query executions audited
- All scheduled report executions audited

### 6.3 Data Protection
- Sensitive financial data masked in AI queries
- Export files encrypted at rest
- Scheduled report access validated at send time
- Cross-tenant query prevention in AI engine
- Secure credential storage for external forecast models

---

## 7. Testing Strategy

### 7.1 Unit Tests (Critical Financial Calculations)
1. Revenue aggregation with partial payments
2. Expense aggregation with refunds/reversals
3. Outstanding receivables aging calculations
4. Outstanding payables aging calculations
5. Partial payment treatment in aging
6. Refund/credit note treatment
7. Multi-currency conversion with historical rates
8. Internal transfer exclusion in cash flow
9. Supplier performance weighted averages
10. Delivery performance on-time rate
11. Reconciliation statistics with correct denominators
12. Discrepancy exposure without double counting
13. Forecast generation with confidence intervals
14. Insufficient historical data handling
15. Missing source record handling
16. Dashboard filter combinations
17. Report generation with grouping/sorting
18. Scheduled report idempotency
19. Unauthorized export prevention
20. Cross-tenant analytics isolation
21. AI unsupported claim prevention
22. Concurrent analytics refresh safety

### 7.2 Integration Tests
- End-to-end: Source module → Metric snapshot → Dashboard widget
- Forecast: Historical data → Model → ForecastRecord → Dashboard
- Report: Definition → Execution → Export → Download
- AI: Query → SQL generation → Execution → Evidence citation
- Scheduled: Job trigger → Aggregation → Snapshot → Dashboard update

### 7.3 Security Tests
- Metric access with/without permissions
- Report export with/without permissions
- Cross-tenant data access attempts
- AI query injection attempts
- Export file access validation
- Scheduled report recipient validation

---

## 8. Implementation Roadmap

### Phase 1: Foundation (P15-001 to P15-005)
1. **P15-001** — Repository Audit & Implementation Blueprint ✓ (this document)
2. **P15-002** — Business Intelligence Domain Model & Analytics Architecture
3. **P15-003** — Analytics Data Architecture & Source Integration
4. **P15-004** — BusinessPulse Database Schema & Migration Implementation
5. **P15-005** — Metric Definition & Calculation Engine

### Phase 2: Executive Financial Intelligence (P15-006 to P15-012)
6. **P15-006** — Executive Dashboard Architecture
7. **P15-007** — Revenue & Incoming Payment Analytics
8. **P15-008** — Expense & Outgoing Payment Analytics
9. **P15-009** — Cash Position & Liquidity Visibility
10. **P15-010** — Outstanding Receivables & Payables Analytics
11. **P15-011** — Cash Flow Analysis & Historical Movement
12. **P15-012** — Financial Period Comparison & Trend Analysis

### Phase 3: Procurement & Supplier Intelligence (P15-013 to P15-017)
13. **P15-013** — Procurement Performance Analytics
14. **P15-014** — Supplier Performance Intelligence
15. **P15-015** — Supplier Concentration & Dependency Analysis
16. **P15-016** — Purchase Price & Cost Trend Analytics
17. **P15-017** — Procurement Cycle Time & Approval Efficiency

### Phase 4: Delivery & Operational Intelligence (P15-018 to P15-021)
18. **P15-018** — Delivery & Fulfilment Performance Analytics
19. **P15-019** — Supplier Delivery Reliability Analytics
20. **P15-020** — Service Completion & Contractual Milestone Analytics
21. **P15-021** — Operational Bottleneck & Process Efficiency Analytics

### Phase 5: Payment & Reconciliation Intelligence (P15-022 to P15-025)
22. **P15-022** — Payment Performance & Settlement Analytics
23. **P15-023** — Payment Delay & Collection Efficiency Analytics
24. **P15-024** — Bank Reconciliation Performance Analytics
25. **P15-025** — Reconciliation Accuracy & Data Quality Analytics

### Phase 6: Discrepancy & Risk Intelligence (P15-026 to P15-029)
26. **P15-026** — Financial Discrepancy Analytics
27. **P15-027** — Financial Exposure & Potential Loss Analytics
28. **P15-028** — Investigation Performance & Resolution Analytics
29. **P15-029** — Business Risk Indicator Framework

### Phase 7: Forecasting & AI-Assisted Intelligence (P15-030 to P15-035)
30. **P15-030** — Historical Data Preparation & Forecasting Readiness
31. **P15-031** — Cash Flow Forecasting Engine
32. **P15-032** — Receivables & Payables Forecasting
33. **P15-033** — Supplier Performance Forecasting
34. **P15-034** — AI-Powered Business Insights & Natural Language Analytics
35. **P15-035** — Automated Executive Summary & Business Intelligence Narratives

### Phase 8: Reporting & Data Visualization (P15-036 to P15-039)
36. **P15-036** — BusinessPulse Reporting Engine
37. **P15-037** — Custom Report Builder & Saved Reports
38. **P15-038** — Financial Charts, Visualizations & Dashboard Widgets
39. **P15-039** — Scheduled Reports, Export & Distribution

### Phase 9: Dashboards & User Experience (P15-040 to P15-042)
40. **P15-040** — BusinessPulse Main Dashboard & Navigation
41. **P15-041** — Role-Based Analytics, Security & Automated Testing
42. **P15-042** — BusinessPulse Final Validation, Documentation & Phase Handoff

---

## 9. Key Implementation Decisions

1. **No Data Duplication** — BusinessPulse reads from transactional modules; never creates duplicate financial ledgers
2. **Metric Definitions as First-Class Citizens** — Every metric versioned, auditable, with formula provenance
3. **Hybrid Query Strategy** — Direct for real-time, materialized for historical/executive
4. **Decimal-First Architecture** — All monetary calculations use `Decimal`/`Numeric(19,4)`
5. **Currency Explicit Everywhere** — No implicit base currency; exchange rates explicit
6. **Actuals vs Estimates Separation** — Forecasts, AI insights clearly labeled and isolated
7. **Calculation Provenance** — Every dashboard value traces to `AnalyticsSnapshot` with source query hash
8. **Data Quality Built-In** — Completeness, freshness, coverage metrics for every analytical source
9. **Forecasting Only When Justified** — Readiness assessment (P15-030) gates all forecasting
10. **AI as Assistant, Not Authority** — Grounded in actual queries, evidence cited, unsupported claims prevented
11. **Reporting Engine Reusable** — Same engine powers dashboards, scheduled reports, ad-hoc exports
12. **Tenant Isolation at Every Layer** — RLS on all analytical tables, cross-tenant prevention in AI

---

*Document Version: 1.0*  
*Status: Ready for Implementation*  
*Next Step: P15-002 — Business Intelligence Domain Model & Analytics Architecture*