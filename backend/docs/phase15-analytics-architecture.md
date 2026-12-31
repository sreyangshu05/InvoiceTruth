# Phase 15 — BusinessPulse: Analytics Data Architecture & Source Integration

## P15-003 — Analytics Data Architecture & Source Integration

**Status:** Implementation in Progress
**Date:** 2026-12-15

---

## 1. Executive Summary

This document defines the analytical data architecture for BusinessPulse, evaluating integration patterns between InvoiceTruth's transactional modules and the analytical layer. The architecture follows a **hybrid approach** combining direct transactional queries for real-time metrics with scheduled materialization for historical and executive dashboards.

**Key Principle:** Avoid premature data warehouse complexity. Leverage existing PostgreSQL capabilities (JSONB, partitioning, indexing) before introducing dedicated analytical storage.

---

## 2. Integration Pattern Evaluation

### 2.1 Evaluated Approaches

| Approach | Description | Pros | Cons | Verdict |
|----------|-------------|------|------|---------|
| **Direct Transactional Queries** | Query operational tables directly | Real-time, always consistent, no sync lag | Load on transactional DB, slow for large scans | ✅ **Primary** for real-time dashboards, drill-downs, ad-hoc queries |
| **Read Replicas** | Route analytical queries to replica | Zero load on primary, real-time | Replication lag, extra infra cost | ✅ **Conditional** — use when analytical load > 20% of primary |
| **Materialized Views** | Pre-computed views refreshed on schedule | Fast queries, consistent snapshots | Refresh locks, limited flexibility | ✅ **Secondary** for executive KPIs, period comparisons |
| **Aggregation Tables** | Dedicated summary tables populated by jobs | Full control, flexible schemas, incremental updates | Staleness, job orchestration | ✅ **Primary** for historical trends, large datasets |
| **Event-Driven Updates** | CDC/outbox messages trigger incremental refresh | Near real-time, minimal latency | Complex ordering, exactly-once semantics | ✅ **Targeted** for critical metrics (cash position, outstanding balances) |
| **Dedicated Warehouse** | Separate analytical DB (ClickHouse, Snowflake, etc.) | Unlimited scale, columnar optimization | Cost, complexity, data duplication | ❌ **Deferred** — not justified at current scale |

### 2.2 Selected Hybrid Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         BUSINESSPULSE ANALYTICAL LAYER                       │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────────┐    ┌──────────────────┐    ┌──────────────────┐      │
│  │  REAL-TIME       │    │  SCHEDULED       │    │  EVENT-DRIVEN    │      │
│  │  (Direct Query)  │    │  (Materialized)  │    │  (CDC/Outbox)    │      │
│  ├──────────────────┤    ├──────────────────┤    ├──────────────────┤      │
│  │ • Ad-hoc filters │    │ • Daily snapshots│    │ • Cash position  │      │
│  │ • Drill-downs    │    │ • Hourly aggs    │    │ • Outstanding    │      │
│  │ • Current period │    │ • Trend data     │    │   balances       │      │
│  │ • < 10k rows     │    │ • > 100k rows    │    │ • Payment events │      │
│  │ • < 500ms SLA    │    │ • Hourly refresh │    │ • < 5s SLA       │      │
│  └────────┬─────────┘    └────────┬─────────┘    └────────┬─────────┘      │
│           │                       │                       │                 │
│           ▼                       ▼                       ▼                 │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                    METRIC CALCULATION ENGINE                          │   │
│  │  • Executes parameterized SQL from MetricDefinition                  │   │
│  │  • Writes AnalyticsSnapshot (provenance, freshness, query hash)      │   │
│  │  • Updates AggregationRecord (pre-computed for dashboards)           │   │
│  │  • Emits DataQualityIndicator                                         │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌──────────────────────────────────────────────────────────────────────┐   │
│  │                      CONSUMER LAYER                                   │   │
│  │  • Dashboards (widgets read snapshots/aggregations)                  │   │
│  │  • Reports (execute saved definitions)                               │   │
│  │  • Forecasts (consume snapshots as training data)                    │   │
│  │  • AI Analytics (grounded queries against snapshots)                 │   │
│  └──────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Source Module Change Propagation

### 3.1 Propagation Mechanisms by Module

| Module | Critical Metrics | Propagation Mechanism | Latency Target |
|--------|------------------|----------------------|----------------|
| **PayMatch** | Cash position, outstanding payables, reconciliation rate | Event-driven (OutboxMessage on PaymentRecord/PaymentAllocation/BankTransaction changes) + Daily snapshot | < 5s (event), 1hr (snapshot) |
| **PurchaseVerify** | Outstanding receivables, PO performance, invoice aging | Event-driven (OutboxMessage on PurchaseInvoice/VerificationDecision changes) + Daily snapshot | < 5s (event), 1hr (snapshot) |
| **DeliveryProof** | Delivery performance, on-time rate, partial deliveries | Event-driven (OutboxMessage on GoodsReceipt/AcceptanceRecord changes) + Daily snapshot | < 5s (event), 1hr (snapshot) |
| **DiscrepancyIQ** | Exposure, investigation duration, resolution rate | Event-driven (OutboxMessage on DiscrepancyFinding/InvestigationCase changes) + Daily snapshot | < 5s (event), 1hr (snapshot) |
| **WorkflowFlow** | Cycle times, approval duration, bottlenecks | Event-driven (OutboxMessage on WorkflowExecution/WorkflowTask/ApprovalRequest changes) + Daily snapshot | < 5s (event), 1hr (snapshot) |
| **TruthOCR** | Processing time, extraction confidence | Hourly aggregation job | 1hr |
| **DocumentHub** | Document volume, processing states | Hourly aggregation job | 1hr |
| **EntityLink** | Supplier/customer master data quality | Daily quality check job | 24hr |

### 3.2 Event-Driven Propagation Design

**Outbox Pattern (Already Implemented in InvoiceTruth):**

```python
# Transactional modules emit OutboxMessage on critical changes
# BusinessPulse consumes via dedicated handler

# Example: PayMatch payment allocation change
class PaymentAllocationHandler:
    def handle(self, message: OutboxMessage):
        if message.payload["event_type"] in ("allocation_created", "allocation_reversed"):
            # Trigger incremental refresh for affected metrics
            refresh_metrics_incremental(
                metric_codes=["outstanding_payables", "payables_aging", "reconciliation_rate"],
                organization_id=message.payload["organization_id"],
                dimension_filters={"supplier": message.payload["supplier_entity_id"]}
            )
```

**Event Types That Trigger Incremental Refresh:**

| Domain Event | Affected Metrics | Dimensions Updated |
|--------------|------------------|-------------------|
| `payment_received` | cash_position, outstanding_payables, payables_aging | supplier, currency, account |
| `payment_allocated` | reconciliation_rate, settlement_status | obligation, supplier |
| `invoice_approved` | outstanding_receivables, receivables_aging | customer, currency |
| `goods_received` | delivery_on_time_rate, partial_delivery_rate | supplier, PO |
| `discrepancy_found` | financial_exposure, investigation_count | category, severity |
| `approval_decided` | approval_duration, cycle_time | workflow, department |

### 3.3 Scheduled Aggregation Jobs

**Job Schedule (via `AnalyticsRefreshJob`):**

| Job | Frequency | Lookback | Target Metrics | Aggregation Types |
|-----|-----------|----------|----------------|-------------------|
| **Daily Snapshot** | 02:00 UTC | 1 day | All active metrics | daily |
| **Hourly Aggregation** | Every hour | 2 hours | Cash position, outstanding balances | hourly |
| **Weekly Trends** | Mon 03:00 UTC | 8 weeks | Trend metrics, period comparisons | weekly |
| **Monthly Close** | 1st of month 04:00 | 13 months | Executive KPIs, comparisons | monthly, quarterly |
| **Data Quality** | 06:00 UTC daily | 7 days | All sources | N/A (quality checks) |

**Incremental vs Full Refresh:**

```python
def determine_refresh_strategy(job: AnalyticsRefreshJob, last_run: datetime) -> RefreshStrategy:
    hours_since_last = (now() - last_run).total_seconds() / 3600
    
    if hours_since_last <= job.lookback_hours * 1.5:
        return RefreshStrategy.INCREMENTAL  # Only process changed partitions
    else:
        return RefreshStrategy.FULL_RECOMPUTE  # Backfill gaps
```

---

## 4. Data Flow Architecture

### 4.1 Metric Calculation Pipeline

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌──────────────────┐
│  METRIC     │     │  CALCULATION     │     │  SNAPSHOT       │     │  AGGREGATION     │
│  DEFINITION │────▶│  ENGINE          │────▶│  WRITER         │────▶│  UPDATER         │
└─────────────┘     └──────────────────┘     └─────────────────┘     └──────────────────┘
      │                    │                       │                       │
      ▼                    ▼                       ▼                       ▼
• formula              • Parameterized          • AnalyticsSnapshot    • AggregationRecord
• data_sources          SQL with               • value, sample_size   • metric_values JSONB
• filters               bound params           • query_hash           • dimension_hash
• currency              • Decimal arithmetic   • freshness_hours      • dimension_keys
• time_grain            • Exchange rates       • completeness_pct     • period_start/end
• dimensions            • Exchange rate src    • dimension_values
```

### 4.2 Calculation Engine Implementation

```python
class MetricCalculationEngine:
    """Executes metric definitions and writes snapshots."""
    
    def __init__(self, session: Session):
        self._session = session
        self._exchange_rate_service = ExchangeRateService(session)
    
    def calculate_metric(
        self,
        metric_def: MetricDefinition,
        period_start: datetime,
        period_end: datetime,
        currency: str,
        dimension_filters: dict[str, Any] | None = None,
        trigger_type: str = "scheduled",
        triggered_by: str | None = None,
    ) -> AnalyticsSnapshot:
        """Execute metric calculation and persist snapshot."""
        
        # 1. Build parameterized query from metric definition
        query, params = self._build_query(
            metric_def, period_start, period_end, currency, dimension_filters
        )
        
        # 2. Execute with timing
        start = time.perf_counter()
        result = self._session.execute(text(query), params).fetchone()
        duration_ms = int((time.perf_counter() - start) * 1000)
        
        # 3. Calculate exchange rate if multi-currency
        base_value, rate = self._convert_to_base_currency(
            result.value, currency, metric_def.base_currency, period_end
        )
        
        # 4. Calculate data quality metrics
        freshness = self._calculate_freshness(metric_def.data_sources, period_end)
        completeness = self._estimate_completeness(metric_def, period_start, period_end)
        
        # 5. Create snapshot
        snapshot = AnalyticsSnapshot(
            organization_id=metric_def.organization_id,
            metric_definition_id=metric_def.id,
            metric_version_id=metric_def.current_version_id,
            period_start=period_start,
            period_end=period_end,
            currency=currency,
            value=result.value,
            base_currency_value=base_value,
            exchange_rate=rate,
            sample_size=result.sample_size,
            data_freshness_hours=freshness,
            completeness_pct=completeness,
            calculation_duration_ms=duration_ms,
            source_query_hash=self._hash_query(query, params),
            trigger_type=trigger_type,
            triggered_by=triggered_by,
            dimension_values=dimension_filters,
        )
        
        self._session.add(snapshot)
        
        # 6. Update aggregation records if applicable
        if metric_def.aggregation_function in ("sum", "avg", "count"):
            self._update_aggregation(metric_def, snapshot, dimension_filters)
        
        # 7. Emit data quality indicator
        self._emit_quality_indicator(metric_def, snapshot, freshness, completeness)
        
        return snapshot
```

### 4.3 Exchange Rate Handling

**Multi-Currency Strategy:**

| Currency Treatment | Description | Implementation |
|-------------------|-------------|----------------|
| `single` | All transactions in one currency | No conversion |
| `multi_with_base` | Convert all to base currency at calculation time | Use `exchange_rate_source` (ECB, manual table, FX API) |
| `multi_explicit` | Store values in original currency, convert on display | Store both original and base in snapshot |
| `none` | Non-monetary metric | No conversion |

**Exchange Rate Sources (Priority Order):**
1. **ECB Daily Rates** — Free, reliable, daily publication
2. **Manual Override Table** — `fx_rates` table for organization-specific rates
3. **FX API** — External provider (OpenExchangeRates, CurrencyLayer) for real-time

**Rate Application:**
```python
def _convert_to_base_currency(
    self, 
    value: Decimal, 
    from_currency: str, 
    to_currency: str | None, 
    rate_date: datetime
) -> tuple[Decimal | None, Decimal | None]:
    if not to_currency or from_currency == to_currency:
        return value, Decimal("1.000000")
    
    rate = self._exchange_rate_service.get_rate(
        from_currency, to_currency, rate_date
    )
    return value * rate, rate
```

---

## 5. Data Quality & Observability

### 5.1 Quality Dimensions Monitored

| Dimension | Check | Threshold | Action |
|-----------|-------|-----------|--------|
| **Completeness** | Expected vs actual record count | < 95% | Warning alert, quality indicator |
| **Freshness** | Max age of source data | > max_data_age_hours | Stale snapshot flag, alert |
| **Coverage** | % of expected dimensions present | < 90% | Warning, partial results noted |
| **Consistency** | Cross-source validation (e.g., PO total = sum of items) | Any mismatch | Critical alert, investigation |
| **Validity** | Enum values, required fields, ranges | Any violation | Critical alert, record quarantine |

### 5.2 Data Quality Indicator Emission

```python
def _emit_quality_indicator(
    self, 
    metric_def: MetricDefinition, 
    snapshot: AnalyticsSnapshot,
    freshness_hours: float,
    completeness_pct: float,
):
    """Emit data quality indicator for this metric calculation."""
    
    indicators = []
    
    # Freshness check
    if metric_def.max_data_age_hours and freshness_hours > metric_def.max_data_age_hours:
        indicators.append(DataQualityIndicator(
            organization_id=metric_def.organization_id,
            data_source=metric_def.data_sources[0],
            metric_definition_id=metric_def.id,
            check_type="freshness",
            severity="warning" if freshness_hours < metric_def.max_data_age_hours * 2 else "critical",
            freshness_hours=freshness_hours,
            period_start=snapshot.period_start,
            period_end=snapshot.period_end,
            issues=[{
                "type": "stale_data",
                "max_allowed_hours": metric_def.max_data_age_hours,
                "actual_hours": freshness_hours,
            }],
        ))
    
    # Completeness check
    if metric_def.min_sample_size and snapshot.sample_size < metric_def.min_sample_size:
        indicators.append(DataQualityIndicator(
            organization_id=metric_def.organization_id,
            data_source=metric_def.data_sources[0],
            metric_definition_id=metric_def.id,
            check_type="completeness",
            severity="warning",
            completeness_pct=completeness_pct,
            sample_size=snapshot.sample_size,
            issues=[{
                "type": "insufficient_sample",
                "min_required": metric_def.min_sample_size,
                "actual": snapshot.sample_size,
            }],
        ))
    
    self._session.add_all(indicators)
```

---

## 6. Performance Requirements

### 6.1 SLA Targets

| Query Type | Target Latency | Max Rows Scanned | Strategy |
|------------|----------------|------------------|----------|
| Real-time widget (single metric) | < 200ms | 10k | Direct query with indexes |
| Real-time widget (multi-metric) | < 500ms | 50k | Parallel direct queries |
| Executive dashboard (pre-computed) | < 100ms | N/A | AggregationRecord lookup |
| Historical trend (12 months) | < 1s | 1M | Monthly AggregationRecord |
| Ad-hoc report (filtered) | < 5s | 100k | Direct query + pagination |
| Forecast generation | < 30s | N/A | Background job |
| AI query execution | < 10s | 50k | Controlled query + timeout |

### 6.2 Indexing Strategy for Analytical Queries

```sql
-- AnalyticsSnapshot: Primary query patterns
CREATE INDEX ix_analytics_snapshots_org_metric_period 
ON analytics_snapshots (organization_id, metric_definition_id, period_start, period_end);

CREATE INDEX ix_analytics_snapshots_org_period_currency 
ON analytics_snapshots (organization_id, period_start, period_end, currency);

-- AggregationRecord: Dashboard queries
CREATE INDEX ix_aggregation_records_org_type_period 
ON aggregation_records (organization_id, aggregation_type, period_start, period_end);

CREATE INDEX ix_aggregation_records_dim_hash 
ON aggregation_records (dimension_hash);

-- DataQualityIndicator: Monitoring queries
CREATE INDEX ix_data_quality_org_source_severity 
ON data_quality_indicators (organization_id, data_source, severity);
```

### 6.3 Partitioning Strategy (Future)

When `analytics_snapshots` exceeds 100M rows:
```sql
-- Partition by period_start (monthly)
ALTER TABLE analytics_snapshots 
PARTITION BY RANGE (period_start);

-- Create monthly partitions
CREATE TABLE analytics_snapshots_2026_01 PARTITION OF analytics_snapshots
FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');
```

---

## 7. Source Module Integration Contracts

### 7.1 Required Outbox Events

Each transactional module MUST emit these OutboxMessage events:

**PayMatch:**
```json
{
  "event_type": "payment_allocated",
  "organization_id": "uuid",
  "payload": {
    "payment_record_id": "uuid",
    "obligation_id": "uuid",
    "allocated_amount": "1000.00",
    "currency": "USD",
    "supplier_entity_id": "uuid",
    "financial_account_id": "uuid"
  }
}
```

**PurchaseVerify:**
```json
{
  "event_type": "invoice_verified",
  "organization_id": "uuid",
  "payload": {
    "purchase_invoice_id": "uuid",
    "verification_decision": "matched|partial|exception",
    "matched_amount": "5000.00",
    "variance_amount": "0.00",
    "po_id": "uuid",
    "supplier_entity_id": "uuid"
  }
}
```

**DeliveryProof:**
```json
{
  "event_type": "goods_received",
  "organization_id": "uuid",
  "payload": {
    "goods_receipt_id": "uuid",
    "shipment_id": "uuid",
    "received_quantity": "100",
    "accepted_quantity": "95",
    "rejected_quantity": "5",
    "receipt_date": "2026-12-15T10:30:00Z",
    "po_id": "uuid",
    "supplier_entity_id": "uuid"
  }
}
```

**DiscrepancyIQ:**
```json
{
  "event_type": "finding_created",
  "organization_id": "uuid",
  "payload": {
    "finding_id": "uuid",
    "category_code": "invoice_po_amount",
    "severity": "high",
    "confidence": 0.95,
    "financial_exposure": "2500.00",
    "source_record_type": "purchase_invoice",
    "source_record_id": "uuid"
  }
}
```

### 7.2 BusinessPulse Consumer Registration

```python
# In BusinessPulse module initialization
HANDLERS = {
    "payment_allocated": PaymentAllocatedConsumer,
    "payment_received": PaymentReceivedConsumer,
    "invoice_verified": InvoiceVerifiedConsumer,
    "goods_received": GoodsReceivedConsumer,
    "finding_created": FindingCreatedConsumer,
    "approval_decided": ApprovalDecidedConsumer,
    # ... etc
}
```

---

## 8. Migration & Backfill Strategy

### 8.1 Initial Backfill (One-Time)

```python
def backfill_historical_snapshots(
    metric_def: MetricDefinition,
    start_date: datetime,
    end_date: datetime,
    granularity: str = "daily",
):
    """Backfill historical snapshots for a metric definition."""
    
    periods = generate_periods(start_date, end_date, granularity)
    
    for period_start, period_end in periods:
        # Check if snapshot already exists
        existing = session.query(AnalyticsSnapshot).filter(
            AnalyticsSnapshot.metric_definition_id == metric_def.id,
            AnalyticsSnapshot.period_start == period_start,
            AnalyticsSnapshot.period_end == period_end,
        ).first()
        
        if not existing:
            engine.calculate_metric(
                metric_def, period_start, period_end,
                currency=metric_def.base_currency or "USD",
                trigger_type="backfill",
                triggered_by=f"backfill_{metric_def.code}",
            )
    
    session.commit()
```

### 8.2 Schema Evolution

| Change | Migration Strategy |
|--------|-------------------|
| New metric definition | Insert into `metric_definitions`, create v1 in `metric_versions` |
| Formula change | Create new `MetricVersion`, update `current_version_id` |
| New dimension | Insert into `analytics_dimensions`, update `supported_dimensions` on metrics |
| Currency treatment change | Create new `MetricVersion`, backfill snapshots |
| Aggregation type added | Update `AnalyticsRefreshJob.aggregation_types`, trigger full recompute |

---

## 9. Security & Compliance

### 9.1 Data Access Control

| Layer | Mechanism |
|-------|-----------|
| **Metric Definition** | `required_capability` field, checked on read/create/update |
| **Snapshot Query** | Tenant isolation via `organization_id` FK + RLS |
| **Dashboard Access** | Owner/user/shared_with permissions on `DashboardConfiguration` |
| **Report Execution** | `required_capability` on `ReportDefinition` + tenant scope |
| **Export Download** | Signed URLs, expiry, download limits, role validation |

### 9.2 Data Retention

| Data Type | Retention | Archival |
|-----------|-----------|----------|
| `AnalyticsSnapshot` | 3 years | Compressed to cold storage after 1 year |
| `AggregationRecord` | 5 years | Keep in hot storage |
| `DataQualityIndicator` | 1 year | Delete after 1 year |
| `AnalyticsRefreshJob` logs | 90 days | Delete after 90 days |
| `ForecastRecord` | 2 years | Archive after 6 months |
| `BusinessInsight` | 2 years | Archive after 1 year |
| `InsightQuery` | 90 days | Delete after 90 days |

### 9.3 Audit Trail

All analytical mutations are audited via existing `AuditEvent`:
- Metric definition changes (create/update/deprecate)
- Dashboard configuration changes
- Report executions and exports
- Forecast generations and validations
- AI query executions
- Refresh job triggers and outcomes

---

## 10. Implementation Checklist

### Phase 1: Foundation (P15-004, P15-005)
- [ ] Migration 0024 applied successfully
- [ ] MetricCalculationEngine implemented
- [ ] ExchangeRateService implemented (ECB + manual override)
- [ ] AnalyticsSnapshot writer with provenance
- [ ] AggregationRecord updater
- [ ] DataQualityIndicator emitter

### Phase 2: Source Integration (P15-003 continued)
- [ ] Outbox consumers for all 8 modules registered
- [ ] Incremental refresh triggered on critical events
- [ ] Scheduled AnalyticsRefreshJobs configured
- [ ] Backfill script for historical data

### Phase 3: Core Analytics (P15-006 to P15-012)
- [ ] Financial metric definitions created (revenue, expenses, cash, AR, AP, cash flow)
- [ ] Executive dashboard widgets connected to snapshots
- [ ] Period comparison engine (MoM, QoQ, YoY)

### Phase 4: Domain Analytics (P15-013 to P15-029)
- [ ] Procurement/Supplier/Delivery/Payment/Discrepancy metrics
- [ ] Risk indicator framework

### Phase 5: Forecasting & AI (P15-030 to P15-035)
- [ ] Forecasting readiness assessment
- [ ] Cash flow forecasting engine
- [ ] AI query generator with safety controls
- [ ] Executive narrative generator

### Phase 6: Reporting & Dashboards (P15-036 to P15-042)
- [ ] Reporting engine with custom builder
- [ ] Chart components library
- [ ] Scheduled reports with secure exports
- [ ] Main dashboard with all domains

---

## 11. Appendix: Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| **Hybrid query strategy** | Balances real-time accuracy with historical performance; avoids warehouse complexity |
| **Metric definitions in DB** | Versionable, auditable, accessible to non-engineers, enables dynamic dashboards |
| **Snapshots with query hashes** | Full reproducibility, audit trail, debugging capability |
| **AggregationRecords separate from Snapshots** | Different performance profiles; snapshots for audit, aggregations for dashboards |
| **Event-driven + Scheduled** | Critical metrics near real-time; bulk metrics cost-efficient |
| **Exchange rates at calculation time** | Historical accuracy; rates stored in snapshot for reproducibility |
| **Data quality per metric** | Proactive monitoring; prevents silent degradation |
| **Outbox pattern for propagation** | Leverages existing InvoiceTruth infrastructure; exactly-once semantics |
| **No dedicated warehouse** | Current scale (< 1M transactions/month) handled by PostgreSQL with proper indexing |

---

*Document Version: 1.0*  
*Status: Ready for Implementation*  
*Next Step: P15-004 — BusinessPulse Database Schema & Migration Implementation (COMPLETED via 0024_businesspulse.py)*