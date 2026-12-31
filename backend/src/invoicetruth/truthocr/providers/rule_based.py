"""Deterministic rule-based TruthOCR classification and extraction providers.

Extracts only explicit signals and values present in extracted document text,
attaching page/snippet provenance and honest confidence scores without
fabricating missing fields.
"""

from __future__ import annotations

import re
import time
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from invoicetruth.truthocr.extraction.normalization import (
    CURRENCY_SYMBOLS,
    normalize_currency,
    normalize_date,
    normalize_decimal,
    normalize_invoice_number,
    normalize_tax_id,
)
from invoicetruth.truthocr.providers.base import (
    ClassificationProvider,
    ClassificationResult,
    ExtractionProvider,
    ExtractionResult,
    ProviderCapability,
    ProviderHealth,
)

# Weighted document-type classification patterns: (regex, weight, signal_label)
_CLASSIFICATION_RULES: dict[str, list[tuple[re.Pattern[str], float, str]]] = {
    "credit_note": [
        (re.compile(r"\bcredit\s+note\b", re.I), 0.55, "credit_note_header"),
        (re.compile(r"\bcredit\s+memo\b", re.I), 0.50, "credit_memo_header"),
        (re.compile(r"\boriginal\s+invoice\b", re.I), 0.25, "original_invoice_ref"),
    ],
    "debit_note": [
        (re.compile(r"\bdebit\s+note\b", re.I), 0.55, "debit_note_header"),
        (re.compile(r"\bdebit\s+memo\b", re.I), 0.50, "debit_memo_header"),
    ],
    "purchase_order": [
        (re.compile(r"\bpurchase\s+order\b", re.I), 0.55, "purchase_order_header"),
        (re.compile(r"\bp\.?o\.?\s*(?:number|no\.?|#|num)\b", re.I), 0.25, "po_number_label"),
        (re.compile(r"\bship\s+to\b", re.I), 0.15, "ship_to_label"),
        (re.compile(r"\bdeliver\s+by\b", re.I), 0.10, "deliver_by_label"),
    ],
    "sales_order": [
        (re.compile(r"\bsales\s+order\b", re.I), 0.55, "sales_order_header"),
        (re.compile(r"\border\s+confirmation\b", re.I), 0.35, "order_confirmation"),
    ],
    "delivery_challan": [
        (re.compile(r"\bdelivery\s+challan\b", re.I), 0.65, "delivery_challan_header"),
        (re.compile(r"\bchallan\s*(?:no\.?|number|#)\b", re.I), 0.35, "challan_number"),
    ],
    "goods_receipt_note": [
        (re.compile(r"\bgoods\s+receipt(?:\s+note)?\b", re.I), 0.65, "grn_header"),
        (re.compile(r"\bgrn\s*(?:no\.?|number|#)\b", re.I), 0.35, "grn_number"),
        (re.compile(r"\breceived\s+qty\b", re.I), 0.20, "received_qty"),
    ],
    "proof_of_delivery": [
        (re.compile(r"\bproof\s+of\s+delivery\b", re.I), 0.65, "pod_header"),
        (re.compile(r"\breceived\s+by\b", re.I), 0.20, "received_by"),
        (re.compile(r"\bdelivery\s+date\b", re.I), 0.15, "delivery_date"),
    ],
    "bank_statement": [
        (re.compile(r"\bbank\s+statement\b", re.I), 0.60, "bank_statement_header"),
        (re.compile(r"\baccount\s+statement\b", re.I), 0.50, "account_statement_header"),
        (re.compile(r"\bopening\s+balance\b", re.I), 0.20, "opening_balance"),
        (re.compile(r"\bclosing\s+balance\b", re.I), 0.20, "closing_balance"),
    ],
    "payment_confirmation": [
        (re.compile(r"\bpayment\s+confirmation\b", re.I), 0.60, "payment_confirmation_header"),
        (re.compile(r"\bwire\s+confirmation\b", re.I), 0.50, "wire_confirmation"),
        (re.compile(r"\btransaction\s+reference\b", re.I), 0.20, "transaction_reference"),
    ],
    "receipt": [
        (re.compile(r"\bpayment\s+receipt\b|\breceipt\b", re.I), 0.45, "receipt_header"),
        (re.compile(r"\bpaid\b|\bamount\s+paid\b", re.I), 0.25, "paid_indicator"),
    ],
    "expense_document": [
        (re.compile(r"\bexpense\s+report\b|\bexpense\s+claim\b", re.I), 0.60, "expense_header"),
        (re.compile(r"\breimbursement\b", re.I), 0.25, "reimbursement"),
    ],
    "contract": [
        (
            re.compile(r"\bmaster\s+services\s+agreement\b|\bcontract\b", re.I),
            0.45,
            "contract_header",
        ),
        (re.compile(r"\beffective\s+date\b", re.I), 0.20, "effective_date"),
        (re.compile(r"\bparties\b|\bhereby\s+agree\b", re.I), 0.20, "contract_clauses"),
    ],
    "service_agreement": [
        (re.compile(r"\bservice\s+agreement\b|\bsla\b", re.I), 0.55, "service_agreement_header"),
    ],
    "purchase_invoice": [
        (
            re.compile(r"\bpurchase\s+invoice\b|\bsupplier\s+invoice\b|\btax\s+invoice\b", re.I),
            0.45,
            "purchase_invoice_header",
        ),
        (re.compile(r"\binvoice\b", re.I), 0.30, "invoice_keyword"),
        (re.compile(r"\binvoice\s*(?:no\.?|number|#)\b", re.I), 0.15, "invoice_number_label"),
        (
            re.compile(r"\bvendor\b|\bsupplier\b|\bbill\s+from\b|\bremit\s+to\b", re.I),
            0.15,
            "supplier_cues",
        ),
        (re.compile(r"\bsubtotal\b|\btax\b|\btotal\b", re.I), 0.15, "financial_totals"),
    ],
    "sales_invoice": [
        (re.compile(r"\bsales\s+invoice\b", re.I), 0.50, "sales_invoice_header"),
        (re.compile(r"\binvoice\b", re.I), 0.30, "invoice_keyword"),
        (re.compile(r"\binvoice\s*(?:no\.?|number|#)\b", re.I), 0.15, "invoice_number_label"),
        (re.compile(r"\bsold\s+to\b|\bbill\s+to\b|\bcustomer\b", re.I), 0.12, "customer_cues"),
        (re.compile(r"\bsubtotal\b|\btax\b|\btotal\b", re.I), 0.15, "financial_totals"),
    ],
}


class RuleBasedClassificationProvider(ClassificationProvider):
    """Deterministic keyword- and structure-based document classifier."""

    def __init__(
        self,
        *,
        timeout_seconds: int = 30,
        max_retries: int = 0,
        options: dict[str, Any] | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._options = options or {}

    @property
    def provider_name(self) -> str:
        return "rule_based"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name=self.provider_name,
            stage="classification",
            supported_formats=frozenset({"text/plain"}),
            max_file_size_bytes=10 * 1024 * 1024,
            max_pages=200,
            supported_languages=frozenset({"en"}),
            provides_bounding_boxes=False,
            provides_confidence=True,
            provides_layout_analysis=False,
            estimated_cost_per_page="0",
            cost_currency="USD",
        )

    async def classify(
        self,
        text_pages: list[str],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ClassificationResult:
        started = time.monotonic()
        full_text = "\n".join(text_pages)
        scores: dict[str, float] = {}
        matched_signals: dict[str, list[str]] = {}

        for doc_type, patterns in _CLASSIFICATION_RULES.items():
            total_weight = 0.0
            signals: list[str] = []
            for pattern, weight, label in patterns:
                if pattern.search(full_text):
                    total_weight += weight
                    signals.append(label)
            if total_weight > 0:
                scores[doc_type] = min(round(total_weight, 4), 0.98)
                matched_signals[doc_type] = signals

        # Suppress generic invoice cues when stronger credit/debit/PO/receipt headers dominate
        if "credit_note" in scores and scores["credit_note"] >= 0.50:
            scores.pop("sales_invoice", None)
            scores.pop("purchase_invoice", None)
        elif "debit_note" in scores and scores["debit_note"] >= 0.50:
            scores.pop("sales_invoice", None)
            scores.pop("purchase_invoice", None)
        elif "purchase_order" in scores and "purchase_order_header" in matched_signals.get(
            "purchase_order", []
        ):
            if "invoice_keyword" not in matched_signals.get("purchase_invoice", []):
                scores.pop("purchase_invoice", None)
                scores.pop("sales_invoice", None)

        if scores:
            best_type, best_score = max(scores.items(), key=lambda item: item[1])
            top_signals = matched_signals.get(best_type, [])
            if best_score < 0.35:
                predicted_type = "other_business_document"
                confidence = best_score
            else:
                predicted_type = best_type
                confidence = best_score
        else:
            predicted_type = "unknown"
            confidence = 0.2
            top_signals = []

        return ClassificationResult(
            predicted_type=predicted_type,
            confidence=confidence,
            signals={
                "matched_signals": top_signals,
                "candidate_scores": scores,
                "page_count": len(text_pages),
            },
            provider=self.provider_name,
            model_version="rule-based-v1",
            processing_time_ms=int((time.monotonic() - started) * 1000),
            request_id=f"rb-cls-{correlation_id[:12]}",
            provider_metadata={"engine": "deterministic_rules", "version": "1"},
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=0,
            error_rate=0.0,
            last_check=datetime.now(UTC).isoformat(),
            details={"rule_count": len(_CLASSIFICATION_RULES)},
        )


def _find_line_with_page(
    text_pages: list[str], pattern: re.Pattern[str]
) -> tuple[re.Match[str], int, str] | None:
    """Return the first regex match along with 1-based page number and source line."""
    for page_idx, page_text in enumerate(text_pages, start=1):
        for line in page_text.splitlines():
            match = pattern.search(line)
            if match:
                return match, page_idx, line.strip()
    full_text = "\n".join(text_pages)
    match = pattern.search(full_text)
    if match:
        return match, 1, match.group(0).strip()
    return None


def _extract_labeled_value(
    text_pages: list[str],
    patterns: list[re.Pattern[str]],
) -> tuple[str, int, str] | None:
    for pattern in patterns:
        found = _find_line_with_page(text_pages, pattern)
        if found:
            match, page_num, snippet = found
            value = match.group(1).strip()
            if value:
                return value, page_num, snippet[:240]
    return None


def _extract_amount(
    text_pages: list[str],
    patterns: list[re.Pattern[str]],
) -> tuple[str, str | None, int, str] | None:
    found = _extract_labeled_value(text_pages, patterns)
    if not found:
        return None
    raw_val, page_num, snippet = found
    currency_hint: str | None = None
    code_match = re.search(r"\b(USD|EUR|GBP|INR|CAD|AUD|JPY|CHF|SGD)\b", raw_val)
    if code_match:
        currency_hint = code_match.group(1)
    else:
        for symbol, code in sorted(CURRENCY_SYMBOLS.items(), key=lambda kv: -len(kv[0])):
            if symbol in raw_val:
                currency_hint = code
                break

    dec = normalize_decimal(raw_val)
    if dec.value is None:
        return None
    return str(dec.value), currency_hint, page_num, snippet


def _parse_line_items(text_pages: list[str]) -> tuple[list[dict[str, Any]], int | None, str | None]:
    """Parse structured invoice/PO line items from tabular text lines when present."""
    # Pattern: <description>  <qty>  <unit_price>  <line_total>
    row_pattern = re.compile(
        r"^(?P<desc>[A-Za-z0-9][A-Za-z0-9\s,&./()-]{2,80}?)\s+"
        r"(?P<qty>\d+(?:\.\d+)?)\s+"
        r"[$€£₹]?(?P<unit_price>\d[\d,]*(?:\.\d{1,4})?)\s+"
        r"[$€£₹]?(?P<line_total>\d[\d,]*(?:\.\d{1,4})?)$"
    )
    items: list[dict[str, Any]] = []
    first_page: int | None = None
    first_snippet: str | None = None
    for page_idx, page_text in enumerate(text_pages, start=1):
        for raw_line in page_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue
            low = line.lower()
            if any(h in low for h in ("subtotal", "tax", "total", "balance due", "amount paid")):
                continue
            match = row_pattern.match(line)
            if not match:
                continue
            qty_res = normalize_decimal(match.group("qty"))
            unit_res = normalize_decimal(match.group("unit_price"))
            total_res = normalize_decimal(match.group("line_total"))
            if qty_res.value is None or unit_res.value is None or total_res.value is None:
                continue
            if first_page is None:
                first_page = page_idx
                first_snippet = line[:240]
            items.append(
                {
                    "line_number": len(items) + 1,
                    "description": match.group("desc").strip(),
                    "quantity": str(qty_res.value),
                    "unit_price": str(unit_res.value),
                    "line_total": str(total_res.value),
                }
            )
    return items, first_page, first_snippet


class RuleBasedExtractionProvider(ExtractionProvider):
    """Deterministic schema-guided extractor with field-level provenance."""

    def __init__(
        self,
        *,
        timeout_seconds: int = 30,
        max_retries: int = 0,
        options: dict[str, Any] | None = None,
    ) -> None:
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._options = options or {}

    @property
    def provider_name(self) -> str:
        return "rule_based"

    @property
    def capability(self) -> ProviderCapability:
        return ProviderCapability(
            provider_name=self.provider_name,
            stage="extraction",
            supported_formats=frozenset({"text/plain"}),
            max_file_size_bytes=10 * 1024 * 1024,
            max_pages=200,
            supported_languages=frozenset({"en"}),
            provides_bounding_boxes=False,
            provides_confidence=True,
            provides_layout_analysis=False,
            estimated_cost_per_page="0",
            cost_currency="USD",
        )

    async def extract(
        self,
        text_pages: list[str],
        schema: dict[str, Any],
        *,
        job_id: UUID,
        correlation_id: str,
        layout_hints: dict[str, Any] | None = None,
        options: dict[str, Any] | None = None,
    ) -> ExtractionResult:
        started = time.monotonic()
        properties: dict[str, Any] = schema.get("properties", {})
        schema_title = str(schema.get("title", "generic_v1"))
        data: dict[str, Any] = {}
        provenance: dict[str, dict[str, Any]] = {}
        inferred_currencies: list[str] = []

        def record(field: str, value: Any, page: int, snippet: str, confidence: float) -> None:
            if field not in properties or value in (None, "", []):
                return
            data[field] = value
            provenance[field] = {
                "page": page,
                "bbox": None,
                "snippet": snippet,
                "confidence": confidence,
            }

        # Document number mappings per schema family
        number_specs: list[tuple[str, list[re.Pattern[str]]]] = [
            (
                "invoice_number",
                [
                    re.compile(
                        r"\binvoice\s*(?:number|no\.?|#|id)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                    re.compile(
                        r"\binv\s*(?:no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})", re.I
                    ),
                ],
            ),
            (
                "po_number",
                [
                    re.compile(
                        r"\b(?:purchase\s+order|po)\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "purchase_order_number",
                [
                    re.compile(
                        r"\b(?:purchase\s+order|po)\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "credit_note_number",
                [
                    re.compile(
                        r"\bcredit\s+(?:note|memo)\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "debit_note_number",
                [
                    re.compile(
                        r"\bdebit\s+(?:note|memo)\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "receipt_number",
                [
                    re.compile(
                        r"\breceipt\s*(?:number|no\.?|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "purchase_order_reference",
                [
                    re.compile(
                        r"\b(?:po\s*(?:reference|ref|number|no\.?|#)|purchase\s+order)\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "original_invoice_reference",
                [
                    re.compile(
                        r"\boriginal\s+invoice\s*(?:reference|ref|number|no\.?|#)?\s*[:\-]?\s*([A-Z0-9][A-Z0-9\-_/]{1,40})",
                        re.I,
                    ),
                ],
            ),
            (
                "payment_terms",
                [
                    re.compile(r"\bpayment\s+terms\s*[:\-]\s*(.+)$", re.I),
                ],
            ),
        ]
        for field_name, pats in number_specs:
            if field_name in properties:
                found = _extract_labeled_value(text_pages, pats)
                if found:
                    raw, page_num, snippet = found
                    if field_name.endswith("_number"):
                        norm = normalize_invoice_number(raw)
                        # Preserve verbatim identifier (do not strip prefixes/hyphens)
                        val = raw.strip()
                        conf = max(norm.confidence, 0.75)
                    else:
                        val = raw
                        conf = 0.85
                    record(field_name, val, page_num, snippet, conf)

        # Party names and tax IDs
        party_specs: list[tuple[str, list[re.Pattern[str]]]] = [
            (
                "supplier_name",
                [
                    re.compile(
                        r"\b(?:supplier|vendor|from|seller|billed\s+by)\s*[:\-]\s*(.+)$", re.I
                    ),
                ],
            ),
            (
                "customer_name",
                [
                    re.compile(
                        r"\b(?:customer|buyer|bill\s+to|billed\s+to|sold\s+to)\s*[:\-]\s*(.+)$",
                        re.I,
                    ),
                ],
            ),
            (
                "supplier_tax_id",
                [
                    re.compile(
                        r"\b(?:supplier|vendor|seller)\s+(?:tax\s*id|vat|ein|gstin|tin)\s*[:\-]\s*([A-Z0-9\-]{5,32})",
                        re.I,
                    ),
                    re.compile(r"\b(?:vat|ein|gstin|tax\s*id)\s*[:\-]\s*([A-Z0-9\-]{5,32})", re.I),
                ],
            ),
            (
                "customer_tax_id",
                [
                    re.compile(
                        r"\b(?:customer|buyer)\s+(?:tax\s*id|vat|ein|gstin|tin)\s*[:\-]\s*([A-Z0-9\-]{5,32})",
                        re.I,
                    ),
                ],
            ),
        ]
        for field_name, pats in party_specs:
            if field_name in properties:
                found = _extract_labeled_value(text_pages, pats)
                if found:
                    raw, page_num, snippet = found
                    if field_name.endswith("tax_id"):
                        tax_res = normalize_tax_id(raw)
                        record(
                            field_name,
                            tax_res.normalized or raw,
                            page_num,
                            snippet,
                            max(tax_res.confidence, 0.75),
                        )
                    else:
                        record(field_name, raw, page_num, snippet, 0.85)

        # Dates
        date_specs: list[tuple[str, list[re.Pattern[str]]]] = [
            (
                "invoice_date",
                [
                    re.compile(
                        (
                            "\\b(?:invoice\\s+date|issue\\s+date|date)\\s*[:\\"
                            "-]\\s*([A-Za-z0-9,./\\- ]{6,25})"
                        ),
                        re.I,
                    ),
                ],
            ),
            (
                "due_date",
                [
                    re.compile(r"\bdue\s+date\s*[:\-]\s*([A-Za-z0-9,./\- ]{6,25})", re.I),
                ],
            ),
            (
                "credit_note_date",
                [
                    re.compile(
                        r"\b(?:credit\s+note\s+date|date)\s*[:\-]\s*([A-Za-z0-9,./\- ]{6,25})", re.I
                    ),
                ],
            ),
            (
                "order_date",
                [
                    re.compile(
                        r"\b(?:order\s+date|po\s+date|date)\s*[:\-]\s*([A-Za-z0-9,./\- ]{6,25})",
                        re.I,
                    ),
                ],
            ),
            (
                "payment_date",
                [
                    re.compile(
                        (
                            "\\b(?:payment\\s+date|receipt\\s+date|date)\\s*["
                            ":\\-]\\s*([A-Za-z0-9,./\\- ]{6,25})"
                        ),
                        re.I,
                    ),
                ],
            ),
        ]
        for field_name, pats in date_specs:
            if field_name in properties:
                found = _extract_labeled_value(text_pages, pats)
                if found:
                    raw, page_num, snippet = found
                    date_res = normalize_date(raw.strip())
                    if date_res.value is not None:
                        record(
                            field_name,
                            date_res.value.isoformat(),
                            page_num,
                            snippet,
                            max(date_res.confidence, 0.85),
                        )

        # Monetary totals
        money_specs: list[tuple[str, list[re.Pattern[str]]]] = [
            (
                "subtotal",
                [
                    re.compile(r"\bsub\s*-?\s*total\s*[:\-]?\s*([^\n]+)$", re.I),
                ],
            ),
            (
                "tax_amount",
                [
                    re.compile(
                        r"\b(?:tax\s+amount|vat|gst|sales\s+tax|tax(?:\s*\(\d+%?\))?)\s*[:\-]?\s*([^\n]+)$",
                        re.I,
                    ),
                ],
            ),
            (
                "discount_amount",
                [
                    re.compile(r"\bdiscount(?:\s+amount)?\s*[:\-]?\s*([^\n]+)$", re.I),
                ],
            ),
            (
                "amount_paid",
                [
                    re.compile(r"\bamount\s+paid\s*[:\-]?\s*([^\n]+)$", re.I),
                ],
            ),
            (
                "balance_due",
                [
                    re.compile(r"\bbalance\s+due\s*[:\-]?\s*([^\n]+)$", re.I),
                ],
            ),
            (
                "amount",
                [
                    re.compile(
                        r"\b(?:amount\s+paid|total\s+paid|amount)\s*[:\-]?\s*([^\n]+)$", re.I
                    ),
                ],
            ),
            (
                "total",
                [
                    re.compile(
                        r"\b(?:grand\s+total|total\s+due|invoice\s+total|amount\s+due|total)\s*[:\-]?\s*([^\n]+)$",
                        re.I,
                    ),
                ],
            ),
        ]
        for field_name, pats in money_specs:
            if field_name in properties:
                amt = _extract_amount(text_pages, pats)
                if amt:
                    val, cur, page_num, snippet = amt
                    if cur:
                        inferred_currencies.append(cur)
                    record(field_name, val, page_num, snippet, 0.9)

        # Explicit currency field (prefer explicit label over inferred symbol)
        if "currency" in properties:
            cur_found = _extract_labeled_value(
                text_pages,
                [re.compile(r"\bcurrency\s*[:\-]\s*([A-Za-z$€£¥₹]{1,5})", re.I)],
            )
            if cur_found:
                raw_cur, page_num, snippet = cur_found
                cur_res = normalize_currency(raw_cur)
                if cur_res.iso_code:
                    record("currency", cur_res.iso_code, page_num, snippet, cur_res.confidence)
            elif inferred_currencies:
                record("currency", inferred_currencies[0], 1, inferred_currencies[0], 0.7)

        # Tabular line items
        if "line_items" in properties:
            items, page_num, snippet = _parse_line_items(text_pages)
            if items and page_num is not None and snippet is not None:
                record("line_items", items, page_num, snippet, 0.8)

        # Populate document_type and extraction_confidence if present in schema
        if "document_type" in properties:
            data["document_type"] = schema_title
        if "extraction_confidence" in properties:
            confs = [
                p["confidence"] for p in provenance.values() if p.get("confidence") is not None
            ]
            data["extraction_confidence"] = round(sum(confs) / len(confs), 3) if confs else 0.0

        return ExtractionResult(
            extraction_data=data,
            field_provenance=provenance,
            provider=self.provider_name,
            model_version="rule-based-v1",
            processing_time_ms=int((time.monotonic() - started) * 1000),
            cost_estimate="0",
            cost_currency="USD",
            request_id=f"rb-ext-{correlation_id[:12]}",
            raw_response_ref=None,
        )

    async def health_check(self) -> ProviderHealth:
        return ProviderHealth(
            provider_name=self.provider_name,
            healthy=True,
            latency_ms=0,
            error_rate=0.0,
            last_check=datetime.now(UTC).isoformat(),
            details={"engine": "deterministic_rules"},
        )
