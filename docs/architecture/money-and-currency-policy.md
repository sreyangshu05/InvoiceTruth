# InvoiceTruth Money and Currency Policy

**Phase:** 01 - System Architecture  
**Prompt:** P01-009 - Financial Data Model & Business Rule Architecture  
**Status:** Proposed policy for review  
**Date:** 2026-11-30

## 1. Exact numeric representation

Authoritative money and financial decisions must never use IEEE-754 binary floating-point. Use PostgreSQL `NUMERIC` and Python `Decimal`, constructed from decimal strings or integers. Never construct money from a Python `float`, JavaScript `Number`, or a floating-point database cast.

| Data | Proposed database type | Contract and constraints |
|---|---|---|
| Invoice, tax, payment, allocation, adjustment, balance, refund, statement amount | `NUMERIC(18,4)` | Positive source magnitude unless the model explicitly records an effect/direction; range and scale validated before persistence. |
| Quantity, unit price, unit cost, conversion factor | `NUMERIC(20,6)` | Exact input/provenance retained; line extension is calculated with decimal arithmetic. |
| Tax, discount, withholding, tolerance rate | `NUMERIC(9,6)` | Stored as a percentage value, e.g. `18.000000` means 18%; API and schema name the unit. |
| FX rate, if later approved | `NUMERIC(24,12)` or validated equivalent | Not used for V1 settlement; requires source, timestamp, base/quote currency, and conversion policy. |

These are schema starting points, consistent with the PRD's `DECIMAL(18,4)` example and P01-007. Validate the numeric range, currency scale, tax jurisdictions, and real supplier/bank data before schema freeze. Reject out-of-range or over-scale values with a visible validation result; never allow the database to silently round on insert.

Preserve the exact source text/scale in evidence and normalized input metadata where needed. Canonical decimal text is serialized to JSON as a string. The React client stores edits as strings; any preview uses an exact-decimal library and is non-authoritative. The server recomputes every persisted amount.

## 2. Currency identity and scale

- Store currency as an explicit uppercase ISO 4217 code on each invoice, payment, bank transaction, supplier statement, allocation, and independently reportable amount. A currency symbol is presentation only.
- Validate the code against a versioned supported-currency catalogue. Store the applicable minor-unit exponent and effective catalogue version for display/rounding; do not assume two decimal places for every currency.
- Do not infer currency from browser locale, a symbol alone, supplier location, or a bank narration. If the source currency is ambiguous, mark the record for review.
- V1 requires invoice, payment, and allocation currencies to match. Reject cross-currency allocations. Do not apply a hidden exchange rate or combine currencies in balances/reports.
- V1 FX conversion is out of scope per the PRD. A later conversion must create an immutable conversion record with source amount/currency, target amount/currency, exact rate, source/provider, timestamp, rounding policy, and approver where required.
- A supplier statement is normalized per currency. A source containing multiple currencies is split into one statement section/record per currency while preserving the original document and section references.

## 3. Decimal parsing and calculation

1. Parse source amounts from locale-aware document/import strings into exact decimal values only after an explicit source/tenant format has been selected. Do not guess whether comma or period is a decimal/group separator.
2. Preserve raw amount text and source currency. Normalize thousands separators only under a versioned parser/locale rule.
3. Compute `quantity × unit_price`, discounts, taxable bases, tax, allocations, and balances with decimal arithmetic at the declared intermediate scale. Never round on each low-level operation unless the pinned accounting policy says to.
4. Apply the invoice's immutable calculation-policy version to select tax-inclusive/exclusive treatment, tax aggregation level, rounding mode, scale, discount order, and adjustment direction.
5. Store both the source-observed value and system-calculated value, plus source field IDs/policy version. A difference is an explicit variance; do not overwrite source values.

## 4. Rounding policy

### Deterministic default

Until a launch jurisdiction and statutory tax policy are approved (`D-01`), the proposed general-purpose default is:

- Round to the currency's configured minor unit at the policy-defined posting boundary.
- Use decimal `ROUND_HALF_UP` as the initial baseline. A jurisdiction-specific rule may replace it only through a versioned, approved policy; never rely on a language/database default.
- For a tax component, calculate `taxable_base × rate / 100` exactly, then round the component at the configured tax boundary.
- For a line, calculate net and discount exactly; calculate its tax components under their configured rules; derive gross from the persisted rounded components. Do not recalculate with display-formatted values.
- For an invoice-total tax policy, preserve the original header tax and the calculated tax. Any residual between header and line/component sums is an explicit invoice-level rounding adjustment under the pinned policy; do not distribute it arbitrarily across lines.

The chosen rounding policy is stored with version/effective date, currency/jurisdiction, rounding mode, aggregation boundary, and actor/approval metadata. Reprocessing an old invoice uses its original policy snapshot unless an authorized recalculation creates a new version.

### Tolerance is not a rounding mode

PRD `BR-05` gives example defaults of `±₹1` and `±$0.05`; these are examples, not globally valid constants. Configure tolerance by tenant/entity, currency, comparison type, and effective policy version. Tolerance may auto-resolve only a documented total/tax rounding variance within the configured limit. It must not:

- Change the source invoice, tax, payment, bank row, or statement amount.
- Hide a missing payment, underpayment, quantity overbill, duplicate, currency mismatch, or unapproved withholding.
- Automatically settle an invoice or authorize `Ready to Pay`.

When tolerance is applied, write an explicit `rounding` adjustment/result with exact signed effect, source values, policy version, and audit provenance.

## 5. Tax representation

Each `InvoiceTaxComponent` stores source tax label/code, normalized code if mapped, jurisdiction, taxable base, percentage rate, exact component amount, currency, inclusive/exclusive treatment, source field/version, and calculation-policy version. Keep line-level components when available; support invoice-level components when the source provides only a header breakdown.

- Preserve source tax amount/rate separately from normalized/calculated values and any accepted correction.
- Do not hard-code GST/VAT/sales-tax rates or jurisdiction schemas while `D-01` is unresolved.
- A code mapping is tenant/jurisdiction/effective-date aware and versioned. An unknown code or ambiguous inclusive/exclusive basis requires review; never default it to zero tax.
- A credit/debit note has its own source tax components and adjustment direction. Do not delete the original invoice's tax record to apply a note.
- Tax-verified exports exclude void, duplicate, and unresolved discrepant invoices per `BR-12`; report eligibility is a separate derived check from settlement.

## 6. Dates and timezone handling

Store values according to what they mean:

| Field class | Storage | Meaning |
|---|---|---|
| Invoice/document date, due date, supplier-statement period, accounting date, effective tax date | SQL `DATE` | A business/calendar date with no time-of-day or timezone conversion. |
| Bank transaction date, bank posted date, value date | SQL `DATE` when the source supplies a date only; retain each separately. | Source-defined bank business dates; never substitute import date. |
| Upload, approval, allocation action, payment observation, import, event/audit time | PostgreSQL `TIMESTAMPTZ` | An instant; normalize to UTC in APIs/logs and retain source offset/zone where provided. |
| Tenant timezone | IANA timezone identifier on organization configuration | Controls display and deriving “today”/overdue state; never use the host machine timezone. |

`transaction_date` means the date the source says the financial movement occurred/effected; `posted_date` is the bank/ledger posting date; `value_date` is when the bank applies value/interest. `accounting_date` is the date selected for the tenant's accounting period and may differ from all three. Retain all source-provided dates and record the actor/rule when accounting date is assigned or changed.

Date-only fields are never converted to UTC. Convert instants to a local display date using the tenant's IANA zone at presentation/period evaluation. If an imported local timestamp is ambiguous/nonexistent because of a daylight-saving transition and has no offset, preserve its raw text and require a configured resolution; do not guess. `created_at` and audit event instants are UTC `TIMESTAMPTZ`.

The account period/calendar and timezone must be configured before production. Backdating into a closed period requires a privileged, reasoned adjustment; it does not rewrite the source transaction date or historical audit event.

## 7. Client, API, and reporting boundaries

- JSON request/response amount fields use decimal strings, e.g. `"1234.5000"`, plus an explicit `currency_code`; reject JSON numeric tokens for authoritative amount inputs.
- Decimal strings have a documented max precision/scale; reject excess scale/range rather than silently rounding.
- Frontend display uses locale formatting only after parsing exact decimal text. Never round-trip a formatted display string as canonical data.
- CSV imports and exports retain a canonical decimal representation and separate currency code. Locale formatting belongs in an explicitly selected import/export profile.
- PostgreSQL `NUMERIC` is used for exact totals. Reports state their policy version and `as_of` freshness; materialized totals are rebuildable projections, not payment authorization sources.

## 8. Review and approval gates

The numeric types and `ROUND_HALF_UP` baseline are proposals, not statutory accounting advice. Before schema freeze, validate currencies, maximum invoice amounts, permitted scale, jurisdiction/tax rules, accounting date/closed-period policy, and tolerance settings with finance/legal owners and representative supplier/bank files. Record approved choices and effective dates in the versioned policy catalogue.

## 9. Related documents

- [Financial Data Model](./financial-data-model.md)
- [Financial Business Rules](./financial-business-rules.md)
- [Financial Data Strategy](./financial-data-strategy.md)
- [P00-012 Functional Requirements](../P00-012-Functional-Requirements-Specification.md)
- [P00-013 Non-Functional Requirements](../P00-013-Non-Functional-Requirements-Specification.md)
- [Open Decisions](../InvoiceTruth_Open_Decisions.md)
