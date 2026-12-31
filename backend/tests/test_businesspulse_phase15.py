"""Verification tests for BusinessPulse Phase 15 BP-001–BP-010 implementations."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from invoicetruth.businesspulse.service.extensions import (
    backtest_forecast,
    compute_data_quality_score,
    evaluate_risk_alerts,
    forecast_series,
    is_schedule_due,
    parse_nl_query,
    render_report_csv,
    render_report_pdf,
    render_report_xlsx,
    summarize_insight_feedback,
)


def test_forecast_series_and_backtest() -> None:
    series = [100.0, 110.0, 120.0, 130.0, 140.0, 150.0, 160.0]
    preds = forecast_series(series, horizon=3)
    assert len(preds) == 3
    assert preds[0] > series[-1]

    metrics = backtest_forecast(series, holdout=2)
    assert metrics["mae"] >= 0.0
    assert metrics["mape"] >= 0.0

    with pytest.raises(ValueError):
        backtest_forecast([1.0, 2.0], holdout=2)


def test_parse_nl_query_extracts_intent_metric_and_grouping() -> None:
    parsed = parse_nl_query("Show monthly payment forecast by supplier for the last quarter")
    assert parsed["intent"] == "forecast"
    assert parsed["metric"] == "payment_total"
    assert parsed["group_by"] == "supplier"
    assert parsed["period_days"] == 90


def test_render_report_csv_is_formula_safe() -> None:
    csv_text = render_report_csv(
        ["vendor", "amount"],
        [{"vendor": "=SUM(A1)", "amount": "125.00"}],
    )
    assert "'=SUM(A1)" in csv_text
    assert "vendor,amount" in csv_text


def test_is_schedule_due() -> None:
    now = datetime.now(UTC)
    assert is_schedule_due(None, interval_minutes=60, now=now) is True
    assert is_schedule_due(now - timedelta(minutes=30), interval_minutes=60, now=now) is False
    assert is_schedule_due(now - timedelta(minutes=61), interval_minutes=60, now=now) is True


def test_compute_data_quality_score() -> None:
    rows = [
        {"id": "1", "vendor": "Acme", "amount": 100},
        {"id": "1", "vendor": "", "amount": 200},
    ]
    score = compute_data_quality_score(rows, required_fields=["vendor", "amount"])
    assert score["completeness"] == 0.75
    assert score["uniqueness"] == 0.5
    assert 0.0 < score["overall"] < 1.0


def test_evaluate_risk_alerts() -> None:
    alerts = evaluate_risk_alerts(
        {"discrepancy_rate": 0.15, "late_payment_ratio": 0.02},
        {"discrepancy_rate": 0.10, "late_payment_ratio": 0.05},
    )
    assert len(alerts) == 1
    assert alerts[0].metric == "discrepancy_rate"
    assert alerts[0].severity == "critical"


def test_summarize_insight_feedback() -> None:
    summary = summarize_insight_feedback(["accepted", "actioned", "dismissed", "accepted"])
    assert summary["total_reviewed"] == 4
    assert summary["acceptance_rate"] == 0.75


def test_render_report_pdf_and_xlsx_produce_valid_containers() -> None:
    import io
    import zipfile

    columns = ["vendor", "amount"]
    rows = [{"vendor": "Acme (Corp)", "amount": "125.00"}]

    pdf_bytes = render_report_pdf("Spend Report", columns, rows)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert b"%%EOF" in pdf_bytes
    assert b"Spend Report" in pdf_bytes

    xlsx_bytes = render_report_xlsx(columns, rows)
    with zipfile.ZipFile(io.BytesIO(xlsx_bytes), "r") as zf:
        names = set(zf.namelist())
        assert "[Content_Types].xml" in names
        assert "xl/worksheets/sheet1.xml" in names
        sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "Acme (Corp)" in sheet
