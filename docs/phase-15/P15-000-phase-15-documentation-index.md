# P15-000 — Phase 15 (BusinessPulse) Documentation Index

## Overview

This document provides the Phase 15 (`docs/phase-15`) index following the repository's `docs/phase-08` through `docs/phase-14` formatting convention.

- **Module:** BusinessPulse (Financial Intelligence, Forecasting, Dashboards, Reporting, AI Insights)
- **Phase:** 15
- **Backend Module:** [`backend/src/invoicetruth/businesspulse/`](../../backend/src/invoicetruth/businesspulse/)
- **Extensions Module:** [`backend/src/invoicetruth/businesspulse/service/extensions.py`](../../backend/src/invoicetruth/businesspulse/service/extensions.py) (`BP-001`–`BP-010` helpers)
- **Audit Reports:** [`backend/docs/phase15-businesspulse-audit.md`](../../backend/docs/phase15-businesspulse-audit.md), [`backend/docs/phase15-analytics-architecture.md`](../../backend/docs/phase15-analytics-architecture.md)
- **Verified Tests:** `backend/tests/test_businesspulse_security.py`, [`backend/tests/test_businesspulse_phase15.py`](../../backend/tests/test_businesspulse_phase15.py)
- **Last Updated:** 2026-12-29

---

## Phase 15 Defect Remediation (`BP-001`–`BP-010`)

| ID | Status | Implementation |
| :--- | :--- | :--- |
| BP-001 | ✅ Helper implemented | `forecast_series()` — Holt's linear exponential smoothing in `service/extensions.py` |
| BP-002 | ✅ Helper implemented | `parse_nl_query()` — structured intent/metric/group-by/period parser |
| BP-003 | ✅ Helper implemented | `render_report_csv()` — formula-safe CSV export renderer |
| BP-004 | ✅ Helper implemented | `is_schedule_due()` — elapsed-interval schedule trigger check |
| BP-005 | ✅ Helper implemented | `compute_data_quality_score()` — completeness, uniqueness & overall score |
| BP-006 / BP-007 | Tracked (Frontend) | Dashboard sharing UI, drill-down routing, and multi-currency widgets |
| BP-008 | ✅ Helper implemented | `evaluate_risk_alerts()` — threshold breach alert generator (`warning`/`critical`) |
| BP-009 | ✅ Helper implemented | `backtest_forecast()` — holdout MAE/MAPE backtest evaluation |
| BP-010 | ✅ Helper implemented | `summarize_insight_feedback()` — accepted/dismissed/actioned calibration summary |
