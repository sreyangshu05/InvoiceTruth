# InvoiceTruth Financial Formatting Guidelines

**Phase:** 02 - UI/UX Design  
**Prompt:** P02-015 - Data Tables, Financial Forms & Data Visualization  
**Status:** Proposed display guidance; finance/legal policy approval pending  
**Date:** 2026-12-01

## 1. Source of truth and precision boundaries

These are presentation rules, not a financial calculation policy. The [Money and Currency Policy](../architecture/money-and-currency-policy.md) is the architecture source for exact storage, currency identity and rounding. The [Financial Data Model](../architecture/financial-data-model.md) defines source records and distinct liability/allocation concepts.

- Authoritative amounts and financial decisions use exact decimals, not IEEE-754 binary floating-point.
- API amount values are decimal strings with an explicit ISO 4217 `currency_code`; the client keeps edits as strings and any preview uses an exact-decimal library.
- Preserve raw/source-extracted text and canonical normalized decimal separately. Formatted display is never written back as source truth.
- The proposed schema scale `NUMERIC(18,4)` for money and `NUMERIC(20,6)` for quantities/unit prices is a starting point, not permission to silently round excess precision.
- Currency minor-unit exponent and versioned policy guide display and posting/rounding boundaries. Display rounding must not alter persisted source values, calculations or reconciliation.
- The initial proposed posting baseline is decimal `ROUND_HALF_UP` at the policy-defined boundary; use the approved versioned jurisdiction-specific policy if it differs.

## 2. Currency presentation

1. Format using the record's explicit ISO 4217 code and selected locale. Never infer currency from browser locale, a symbol alone, supplier location or narration.
2. For a single-currency view, show the currency symbol/code in the column header or each row according to context. Use the code per row whenever symbols are ambiguous or currencies are mixed.
3. Never sum or chart currencies together in V1. V1 FX conversion is out of scope; cross-currency allocations are rejected.
4. Respect configured currency minor units (including zero-, two- and three-decimal currencies); never hard-code two decimal places universally.
5. If a valid stored/policy amount has precision beyond the ordinary display scale, preserve access to the exact value and make any display rounding explicit where material. Do not silently round a value that changes a decision.
6. Locale controls digit grouping, decimal separator, symbol placement and negative formatting. Avoid manually concatenating symbols or separators.
7. Screen, export and source views are not interchangeable: a formatted screen value may be localized, while canonical exports use decimal text and a separate currency code.

### Implementation caution

Do not convert canonical decimal strings to JavaScript `Number` to make them format conveniently. Use an exact-decimal-aware formatter/library and test its locale/currency behavior; server validation and persistence remain authoritative. Any client-side total is advisory and must be recomputed by the server.

## 3. Signs, directions and missing values

- Show the sign using locale-aware negative formatting and provide a textual/structural direction (debit/credit, increase/decrease, payment/refund) where it affects interpretation.
- Do not rely on red/green, arrow direction or parentheses alone to convey debit/credit or profit/loss.
- Preserve source debit and credit as separate positive amounts where the source/model defines them that way; document each source's accounting perspective. Bank-statement and supplier-statement debit/credit meanings must not be conflated.
- A positive amount is not necessarily a payment, settlement or credit balance; label the measure and direction.
- Distinguish true zero from missing, not provided, unknown, not applicable and unavailable.
- Never display absent amount, tax or quantity as `0` or `0.00`.
- Refunds, reversals, credits and adjustments retain their separate type/reference and do not overwrite original events.

## 4. Monetary values, calculations and rounding

- Keep all calculation inputs/outputs at exact decimal precision using the approved calculation policy.
- Do not calculate from formatted display values. Do not round each intermediate line or tax computation unless the versioned policy specifies the boundary.
- Header, line, tax and calculated totals remain separately inspectable. A residual is an explicit adjustment/variance, not a hidden balancing change.
- Any rounded display should retain an accessible exact-value explanation when the difference could affect comparison or decision-making.
- Do not use tolerance to alter a source invoice, payment, bank row or statement amount. Tolerance and adjustments are labeled and policy-versioned.
- Comparisons show both operands, signed difference, currency/units, and comparison basis; a difference of zero is not proof of verification.

## 5. Quantities, units, rates and tax

| Value type | Presentation rules |
|---|---|
| Quantity | Show quantity and UOM together; keep source precision and approved normalization visible |
| Unit price/cost | Show currency per unit (for example, `USD / item`) and unit precision; do not compare different UOMs without explicit conversion |
| Tax/discount/tolerance rate | Include `%`; do not present `18` without its unit; preserve source and normalized rates separately |
| Taxable base/tax amount | Show currency and source/jurisdiction treatment; distinguish header- and line-level components |
| FX rate | Not used in V1; if later approved, label base/quote currencies, rate source and timestamp |
| Percent change | State numerator/baseline or comparison period and handle zero baseline explicitly |

Do not hard-code tax rates or jurisdictions. Unknown tax code or ambiguous inclusive/exclusive basis is “Needs review,” not zero tax. Tax display does not confer tax verification or report eligibility.

## 6. Dates and periods

- Keep business dates (invoice, due, statement period, accounting date) as date-only values; do not shift them through UTC.
- Display instants (upload, event, approval, allocation, import) in tenant timezone and preserve source offset/zone where required.
- Identify which date is filtered/sorted: transaction, posted, value, invoice, due, accounting or import date.
- Show exact resolved start/end dates for a date-range preset. State whether end date is inclusive and the tenant timezone for timestamp-based reports.
- Do not substitute import date for a bank transaction/posted/value date.
- Use locale date order only with an unambiguous date label or month name; avoid ambiguous numeric-only dates across locales.

## 7. Tables, summaries and exports

- Use right-aligned tabular figures and a stable decimal/currency context per column.
- Keep source and normalized/calculated values visually distinct and labeled.
- State `as of`, period, currency, unit and freshness for summaries.
- A table total includes only the explicitly stated scope and compatible currency/unit; explain excluded/filtered records if material.
- CSV/other canonical exports use decimal strings and separate currency codes, with an explicitly selected locale/import profile where parsing is involved.
- Exported display values must not silently lose precision or bypass field-level authorization. Revalidate permission at generation and download.
- Charts use the same exact data and scope as their accessible table and summary.

## 8. Accessible examples

| Situation | Recommended display |
|---|---|
| Known zero | `USD 0.00` (precision follows currency/policy) |
| Missing source amount | `Not provided` |
| Ambiguous currency | `Currency needs review` rather than inferring a symbol |
| Mixed currencies | Separate rows/totals per currency; no combined total |
| Debit/credit | Labeled direction or separate debit/credit columns, plus value and currency |
| Source differs from normalized | Show both values with “Source” and “Normalized” labels and the explicit variance |
| Stale summary | Label its `as of` time and freshness; do not use it for consequential authorization |

Examples illustrate presentation only; they do not prescribe a statutory accounting format.

## 9. Related specifications

- [Financial Data Components](./financial-data-components.md)
- [Data Table Specification](./data-table-specification.md)
- [Chart Guidelines](./chart-guidelines.md)
- [Typography System](./typography-system.md)
- [Money and Currency Policy](../architecture/money-and-currency-policy.md)
- [Financial Data Model](../architecture/financial-data-model.md)

