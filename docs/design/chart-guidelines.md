# InvoiceTruth Chart Guidelines

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-015 - Data Tables, Financial Forms & Data Visualization  
**Status:** Proposed guidelines  
**Date:** 2026-12-01

## 1. When to use a chart

Use a chart only when it makes a comparison, trend or distribution materially easier to understand. Every chart answers a named question, identifies its scope/date/currency/unit, and has an equivalent accessible data table or descriptive summary. If precise lookup is the main task, use a table instead.

Avoid decorative charts, unexplained gauges, three-dimensional effects, sparklines without an accessible value summary, and pie/donut charts for financial amounts. Do not imply causation from a visual correlation.

## 2. Chart selection

| User question | Recommended form | Guardrails |
|---|---|---|
| How has a single measure changed over time? | Line chart | Use consistent time intervals; do not connect missing values as known observations |
| How do categories/periods compare? | Bar/column chart | Include a zero baseline for magnitude comparisons; label categories and units |
| How is a total split across comparable categories? | Stacked bar only when components are mutually exclusive and sum to the stated total | State the denominator; do not stack incompatible currencies/units |
| How does a financial balance bridge from opening to closing? | Waterfall only when every signed movement and reconciliation equation is explicit | Show opening/closing and all movements; reconcile exactly to the stated balance |
| How many items occupy each state? | Labeled bar chart or table | Status counts are not financial amounts; use visible labels and non-color markers |

## 3. Financial trend charts

- Display measure name, currency code, date field, period, aggregation method and `as of` freshness.
- Do not combine currencies, tax bases, units or incompatible periods into one axis.
- State whether a point is cash movement, invoice amount, outstanding liability, allocated amount or another exact measure.
- Use exact source/calculated data for plotting; rounding is visual presentation only.
- If amounts are negative, preserve sign and baseline. Do not truncate axes in a way that exaggerates differences.
- Show missing periods as gaps/unknown, not zero, unless zero is known.
- Do not forecast or interpolate unless the method and uncertainty are clearly described and approved.
- Tooltips can add detail but cannot be the only way to access a value or comparison.

## 4. Reconciliation status visualizations

Use separate, labeled series or panels for association, evidence review, approval and settlement. Do not stack those distinct lifecycle axes into a single “complete” percentage. A matched count does not mean verified or settled; approval count does not indicate payment execution.

Use the proposed chart-series tokens from the [Colour System](./color-system.md), with labels, patterns/markers and accessible descriptions. Status colors and chart colors must not imply a financial outcome or replace a status label. Green only represents an exact verified/settled condition defined by the status policy.

## 5. Axes, labels and interaction

- Label each axis with measure and unit. Add currency to the chart title/axis or explicit series label.
- Use concise, non-truncated dates with timezone/date-field context when relevant.
- Tick marks and scales remain consistent across comparable charts.
- Bar magnitude axes start at zero unless a documented analytical reason requires another scale; if not zero, make the range explicit.
- Do not round tick labels so far that distinct values appear equal or reverse ordering.
- Interactive filters, legend toggles and date-range changes update the accessible chart description and equivalent table.
- Hover is optional; keyboard and touch users can inspect each value.

## 6. Accessibility and responsive behavior

- Provide a descriptive title and concise text summary (metric, period, notable comparison).
- Expose a semantic data table/downloadable data view with the same authorization and scope.
- Color is never the only series distinction. Use direct labels, marker shape, line style, hatch or explicit series naming.
- Ensure foreground, lines, data marks, focus and grid lines meet the applicable contrast checks against actual surfaces.
- Respect reduced motion; charts must not animate continuously or distract from financial review.
- On narrow screens, simplify ticks, use scrollable chart with clear affordance, or prefer the table. Preserve labels and values rather than cropping the chart.

## 7. Prohibited chart patterns

- Red/green as the only debit/credit or loss/profit distinction.
- A pie chart with too many slices, unlabeled percentages or misleading normalization.
- Dual axes with different scales that imply a false relationship.
- A zero shown for missing or unavailable data.
- Smooth interpolation across unknown periods.
- Chart-only access to reconciliation, audit or financial values.
- “Paid,” “verified” or “delivered” labels inferred from a charted match or status count.

## 8. Related specifications

- [Financial Data Components](./financial-data-components.md)
- [Data Table Specification](./data-table-specification.md)
- [Financial Formatting Guidelines](./financial-formatting-guidelines.md)
- [Colour System](./color-system.md)

