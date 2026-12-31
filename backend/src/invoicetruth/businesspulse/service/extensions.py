"""BusinessPulse Phase 15 extensions implementing deterministic BP-001–BP-010 helpers."""

from __future__ import annotations

import csv
import io
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any


def _csv_safe(value: Any) -> str:
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + text
    return text


def forecast_series(
    values: list[float],
    *,
    horizon: int = 3,
    alpha: float = 0.4,
    beta: float = 0.2,
) -> list[float]:
    """Forecast future periods using Holt's linear exponential smoothing (BP-001)."""
    if not values:
        return [0.0] * max(0, horizon)
    if horizon <= 0:
        return []
    if len(values) == 1:
        return [round(float(values[0]), 4)] * horizon

    level = float(values[0])
    trend = float(values[1] - values[0])
    for val in values[1:]:
        prev_level = level
        level = alpha * float(val) + (1.0 - alpha) * (level + trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * trend

    return [round(level + (step * trend), 4) for step in range(1, horizon + 1)]


def backtest_forecast(
    values: list[float],
    *,
    holdout: int = 3,
) -> dict[str, float]:
    """Evaluate forecast accuracy via holdout backtesting returning MAE and MAPE (BP-009)."""
    if len(values) <= holdout or holdout <= 0:
        raise ValueError("values length must exceed holdout and holdout must be > 0")
    train = values[:-holdout]
    actual = values[-holdout:]
    predicted = forecast_series(train, horizon=holdout)

    abs_errors = [abs(a - p) for a, p in zip(actual, predicted, strict=True)]
    mae = sum(abs_errors) / holdout
    pct_errors = [abs(a - p) / abs(a) for a, p in zip(actual, predicted, strict=True) if a != 0]
    mape = (sum(pct_errors) / len(pct_errors) * 100.0) if pct_errors else 0.0
    return {"mae": round(mae, 4), "mape": round(mape, 2)}


def parse_nl_query(query: str) -> dict[str, Any]:
    """Parse a natural-language analytics prompt into structured intent and filters (BP-002)."""
    lowered = query.strip().lower()
    intent = "summary"
    if any(word in lowered for word in ("forecast", "predict", "projection")):
        intent = "forecast"
    elif any(word in lowered for word in ("trend", "over time", "monthly")):
        intent = "trend"
    elif any(word in lowered for word in ("top", "highest", "largest")):
        intent = "ranking"

    metric = "total_spend"
    if "invoice" in lowered:
        metric = "invoice_count"
    elif "discrepanc" in lowered:
        metric = "discrepancy_exposure"
    elif "payment" in lowered:
        metric = "payment_total"

    group_by = None
    if "supplier" in lowered or "vendor" in lowered:
        group_by = "supplier"
    elif "currency" in lowered:
        group_by = "currency"
    elif "month" in lowered:
        group_by = "month"

    period_days = 30
    if "90" in lowered or "quarter" in lowered:
        period_days = 90
    elif "year" in lowered or "365" in lowered:
        period_days = 365

    return {
        "intent": intent,
        "metric": metric,
        "group_by": group_by,
        "period_days": period_days,
        "raw_query": query.strip(),
    }


def render_report_csv(columns: list[str], rows: list[dict[str, Any]]) -> str:
    """Render structured report rows as formula-safe CSV (BP-003)."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow([_csv_safe(col) for col in columns])
    for row in rows:
        writer.writerow([_csv_safe(row.get(col)) for col in columns])
    return buffer.getvalue()


def render_report_pdf(title: str, columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    """Render a minimal valid PDF 1.4 tabular report with stdlib only (BP-003)."""

    def _pdf_escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

    lines = [title, " | ".join(columns)]
    for row in rows:
        lines.append(" | ".join("" if row.get(c) is None else str(row.get(c)) for c in columns))

    stream_parts = ["BT", "/F1 10 Tf", "40 760 Td", "14 TL"]
    for idx, line in enumerate(lines):
        escaped = _pdf_escape(line[:110])
        if idx == 0:
            stream_parts.append(f"({escaped}) Tj")
        else:
            stream_parts.append(f"T* ({escaped}) Tj")
    stream_parts.append("ET")
    stream = "\n".join(stream_parts).encode("latin-1", errors="replace")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream)} >> stream\n".encode("ascii")
        + stream
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_start = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        (
            f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_start}\n%%EOF\n"
        ).encode("ascii")
    )
    return buf.getvalue()


def render_report_xlsx(columns: list[str], rows: list[dict[str, Any]]) -> bytes:
    """Render a valid minimal OpenXML (.xlsx) workbook using stdlib zipfile (BP-003)."""
    import xml.sax.saxutils as saxutils
    import zipfile

    def _cell(ref: str, value: Any) -> str:
        safe = saxutils.escape(_csv_safe(value))
        return f'<c r="{ref}" t="inlineStr"><is><t>{safe}</t></is></c>'

    def _col_letter(index: int) -> str:
        result = ""
        n = index + 1
        while n > 0:
            n, rem = divmod(n - 1, 26)
            result = chr(65 + rem) + result
        return result

    sheet_rows = []
    all_rows = [columns, *[[row.get(c) for c in columns] for row in rows]]
    for row_idx, values in enumerate(all_rows, start=1):
        cells = "".join(_cell(f"{_col_letter(ci)}{row_idx}", v) for ci, v in enumerate(values))
        sheet_rows.append(f'<row r="{row_idx}">{cells}</row>')

    sheet_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<sheetData>{"".join(sheet_rows)}</sheetData></worksheet>'
    )
    workbook_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        '<sheets><sheet name="Report" sheetId="1" r:id="rId1"/></sheets></workbook>'
    )
    rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    wb_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        'Target="worksheets/sheet1.xml"/></Relationships>'
    )
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        '<Override PartName="/xl/worksheets/sheet1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        '</Types>'
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", rels_xml)
        zf.writestr("xl/workbook.xml", workbook_xml)
        zf.writestr("xl/_rels/workbook.xml.rels", wb_rels_xml)
        zf.writestr("xl/worksheets/sheet1.xml", sheet_xml)
    return buf.getvalue()


def is_schedule_due(
    last_run_at: datetime | None,
    *,
    interval_minutes: int,
    now: datetime | None = None,
) -> bool:
    """Return True if a scheduled report interval has elapsed (BP-004)."""
    if interval_minutes <= 0:
        raise ValueError("interval_minutes must be positive")
    if last_run_at is None:
        return True
    current = now or datetime.now(UTC)
    ref = last_run_at if last_run_at.tzinfo else last_run_at.replace(tzinfo=UTC)
    elapsed_minutes = (current - ref).total_seconds() / 60.0
    return elapsed_minutes >= interval_minutes


def compute_data_quality_score(
    rows: list[dict[str, Any]],
    *,
    required_fields: list[str],
    id_field: str = "id",
) -> dict[str, float]:
    """Compute completeness, uniqueness, and overall data quality score in [0, 1] (BP-005)."""
    if not rows:
        return {"completeness": 1.0, "uniqueness": 1.0, "overall": 1.0}

    total_cells = len(rows) * max(1, len(required_fields))
    present_cells = sum(
        1
        for row in rows
        for field in required_fields
        if row.get(field) not in (None, "")
    )
    completeness = present_cells / total_cells

    ids = [row.get(id_field) for row in rows if row.get(id_field) is not None]
    uniqueness = (len(set(ids)) / len(ids)) if ids else 1.0
    overall = round((completeness * 0.7) + (uniqueness * 0.3), 4)
    return {
        "completeness": round(completeness, 4),
        "uniqueness": round(uniqueness, 4),
        "overall": overall,
    }


@dataclass(frozen=True)
class RiskAlert:
    metric: str
    value: float
    threshold: float
    severity: str


def evaluate_risk_alerts(
    metrics: dict[str, float],
    thresholds: dict[str, float],
) -> list[RiskAlert]:
    """Generate structured alerts for metrics breaching configured thresholds (BP-008)."""
    alerts: list[RiskAlert] = []
    for metric, threshold in thresholds.items():
        if metric not in metrics:
            continue
        value = float(metrics[metric])
        if value >= threshold:
            severity = "critical" if value >= threshold * 1.25 else "warning"
            alerts.append(
                RiskAlert(metric=metric, value=value, threshold=threshold, severity=severity)
            )
    return alerts


def summarize_insight_feedback(statuses: list[str]) -> dict[str, Any]:
    """Summarize accepted/dismissed/actioned insight feedback for calibration (BP-010)."""
    counts = {"accepted": 0, "dismissed": 0, "actioned": 0, "other": 0}
    for status in statuses:
        key = status.strip().lower()
        if key in {"accepted", "dismissed", "actioned"}:
            counts[key] += 1
        else:
            counts["other"] += 1
    total_reviewed = counts["accepted"] + counts["dismissed"] + counts["actioned"]
    acceptance_rate = (
        round((counts["accepted"] + counts["actioned"]) / total_reviewed, 4)
        if total_reviewed > 0
        else 0.0
    )
    return {
        "counts": counts,
        "total_reviewed": total_reviewed,
        "acceptance_rate": acceptance_rate,
    }
