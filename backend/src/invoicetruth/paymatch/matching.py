"""Advanced payment matching and reconciliation engine.

P11-019 through P11-027 — Payment Evidence, Candidate Generation, and Matching Engine

Implements deterministic matching with configurable tolerances:
- Exact reference matching (UTR, gateway ID, cheque number)
- Amount/currency matching (exact, partial, FX, fees)
- Date/value date matching (configurable windows)
- Counterparty matching (EntityLink integration)
- Multi-payment/multi-invoice reconciliation
- Confidence scoring and explainable rationale
- Decision engine (matched, partial, unmatched, disputed)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from invoicetruth.paymatch.config import get_paymatch_config
from invoicetruth.paymatch.domain.models import (
    BankTransaction,
    PaymentObligation,
    PaymentRecord,
    ReconciliationException,
    ReconciliationMatch,
    ReconciliationSession,
)
from invoicetruth.paymatch.schemas import (
    ReconciliationMatchType,
    ReconciliationStatus,
)


class MatchAlgorithm(str, Enum):
    """Matching algorithm types."""

    EXACT_REFERENCE = "exact_reference"
    AMOUNT_CURRENCY = "amount_currency"
    DATE_WINDOW = "date_window"
    COUNTERPARTY = "counterparty"
    COMPOSITE = "composite"
    FUZZY_REFERENCE = "fuzzy_reference"


@dataclass
class MatchCandidate:
    """A potential match between a bank transaction and payment/obligation."""

    match_type: ReconciliationMatchType
    entity_type: str  # 'payment_record' or 'payment_obligation'
    entity_id: UUID
    confidence: Decimal
    score_breakdown: dict[str, Decimal]
    explanation: list[str]
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class MatchResult:
    """Result of matching a single transaction."""

    transaction_id: UUID
    candidates: list[MatchCandidate]
    best_candidate: MatchCandidate | None
    status: ReconciliationStatus
    requires_review: bool


class MatchingEngine:
    """Core matching engine for payment reconciliation."""

    def __init__(self, session: Session, organization_id: UUID, config=None):
        self._session = session
        self._org_id = organization_id
        self._config = config or get_paymatch_config()

    def match_transaction(
        self,
        transaction: BankTransaction,
        session_id: UUID | None = None,
    ) -> MatchResult:
        """Find all matching candidates for a bank transaction."""
        candidates = []

        # 1. Exact reference matching (highest confidence)
        exact_matches = self._match_exact_reference(transaction)
        candidates.extend(exact_matches)

        # 2. Amount + currency matching
        amount_matches = self._match_amount_currency(transaction)
        candidates.extend(amount_matches)

        # 3. Date window matching
        date_matches = self._match_date_window(transaction)
        candidates.extend(date_matches)

        # 4. Counterparty matching (EntityLink)
        counterparty_matches = self._match_counterparty(transaction)
        candidates.extend(counterparty_matches)

        # 5. Fuzzy reference matching
        fuzzy_matches = self._match_fuzzy_reference(transaction)
        candidates.extend(fuzzy_matches)

        # Deduplicate and combine scores
        combined = self._combine_candidates(candidates)

        # Sort by confidence descending
        combined.sort(key=lambda c: c.confidence, reverse=True)

        # Determine best candidate and status
        best = combined[0] if combined else None
        status = self._determine_status(best, combined)

        return MatchResult(
            transaction_id=transaction.id,
            candidates=combined,
            best_candidate=best,
            status=status,
            requires_review=status
            in (
                ReconciliationStatus.MANUAL_REVIEW,
                ReconciliationStatus.SUGGESTED,
                ReconciliationStatus.EXCEPTION,
            ),
        )

    def _match_exact_reference(self, transaction: BankTransaction) -> list[MatchCandidate]:
        """Match by exact reference numbers (UTR, gateway ID, cheque #)."""
        candidates = []
        ref = transaction.transaction_reference
        if not ref:
            return candidates

        normalized_ref = ref.strip().upper().replace(" ", "")

        # Check payment records
        payment = self._session.scalar(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == self._org_id,
                PaymentRecord.external_reference_normalized == normalized_ref,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(
                    [
                        "approved",
                        "initiated",
                        "processing",
                        "authorized",
                        "settled",
                        "partially_settled",
                    ]
                ),
            )
        )

        if payment:
            # Verify amount compatibility
            amount_match = self._config.is_within_amount_tolerance(
                payment.amount, transaction.amount
            )
            confidence = Decimal("0.95") if amount_match else Decimal("0.70")

            candidates.append(
                MatchCandidate(
                    match_type=ReconciliationMatchType.EXACT_REFERENCE,
                    entity_type="payment_record",
                    entity_id=payment.id,
                    confidence=confidence,
                    score_breakdown={
                        "reference": Decimal("1.0"),
                        "amount": Decimal("1.0") if amount_match else Decimal("0.5"),
                    },
                    explanation=[
                        f"Exact reference match: {normalized_ref}",
                        f"Payment: {payment.payment_number} ({payment.amount} {payment.currency})",
                    ],
                    metadata={
                        "payment_number": payment.payment_number,
                        "payment_status": payment.status,
                        "amount_match": amount_match,
                    },
                )
            )

        # Check obligations
        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.obligation_number_normalized == normalized_ref,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
            )
        ).all()

        for obl in obligations:
            amount_match = self._config.is_within_amount_tolerance(
                obl.outstanding_amount, transaction.amount
            )
            confidence = Decimal("0.90") if amount_match else Decimal("0.65")

            candidates.append(
                MatchCandidate(
                    match_type=ReconciliationMatchType.EXACT_REFERENCE,
                    entity_type="payment_obligation",
                    entity_id=obl.id,
                    confidence=confidence,
                    score_breakdown={
                        "reference": Decimal("1.0"),
                        "amount": Decimal("1.0") if amount_match else Decimal("0.5"),
                    },
                    explanation=[
                        f"Exact obligation reference match: {normalized_ref}",
                        (
                            f"Obligation: {obl.obligation_number} "
                            f"(Outstanding: {obl.outstanding_amount} "
                            f"{obl.currency})"
                        ),
                    ],
                    metadata={
                        "obligation_number": obl.obligation_number,
                        "outstanding_amount": str(obl.outstanding_amount),
                        "amount_match": amount_match,
                    },
                )
            )

        return candidates

    def _match_amount_currency(self, transaction: BankTransaction) -> list[MatchCandidate]:
        """Match by amount and currency within tolerances."""
        candidates = []

        # Exact amount match on payments
        payments = self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == self._org_id,
                PaymentRecord.currency == transaction.currency,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(
                    [
                        "approved",
                        "initiated",
                        "processing",
                        "authorized",
                        "settled",
                        "partially_settled",
                    ]
                ),
                # Amount within tolerance
            )
        ).all()

        for payment in payments:
            if self._config.is_within_amount_tolerance(payment.amount, transaction.amount):
                confidence = Decimal("0.85")
                candidates.append(
                    MatchCandidate(
                        match_type=ReconciliationMatchType.AMOUNT_CURRENCY,
                        entity_type="payment_record",
                        entity_id=payment.id,
                        confidence=confidence,
                        score_breakdown={
                            "amount": Decimal("1.0"),
                            "currency": Decimal("1.0"),
                        },
                        explanation=[
                            f"Exact amount match: {transaction.amount} {transaction.currency}",
                            f"Payment: {payment.payment_number}",
                        ],
                        metadata={
                            "payment_number": payment.payment_number,
                            "payment_amount": str(payment.amount),
                        },
                    )
                )

        # Match obligations by outstanding amount
        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.currency == transaction.currency,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.outstanding_amount > 0,
            )
        ).all()

        for obl in obligations:
            if self._config.is_within_amount_tolerance(obl.outstanding_amount, transaction.amount):
                confidence = Decimal("0.80")
                candidates.append(
                    MatchCandidate(
                        match_type=ReconciliationMatchType.AMOUNT_CURRENCY,
                        entity_type="payment_obligation",
                        entity_id=obl.id,
                        confidence=confidence,
                        score_breakdown={
                            "amount": Decimal("1.0"),
                            "currency": Decimal("1.0"),
                        },
                        explanation=[
                            f"Exact amount match: {transaction.amount} {transaction.currency}",
                            (
                                f"Obligation: {obl.obligation_number} "
                                f"(Outstanding: {obl.outstanding_amount})"
                            ),
                        ],
                        metadata={
                            "obligation_number": obl.obligation_number,
                            "outstanding_amount": str(obl.outstanding_amount),
                        },
                    )
                )

        return candidates

    def _match_date_window(self, transaction: BankTransaction) -> list[MatchCandidate]:
        """Match by payment date / due date within configurable window."""
        candidates = []
        window_days = self._config.payment_date_window_days

        if window_days <= 0:
            return candidates

        # Match payments by payment date
        start_date = transaction.transaction_date - timedelta(days=window_days)
        end_date = transaction.transaction_date + timedelta(days=window_days)

        payments = self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == self._org_id,
                PaymentRecord.currency == transaction.currency,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(
                    [
                        "approved",
                        "initiated",
                        "processing",
                        "authorized",
                        "settled",
                        "partially_settled",
                    ]
                ),
                PaymentRecord.payment_date >= start_date,
                PaymentRecord.payment_date <= end_date,
            )
        ).all()

        for payment in payments:
            # Only consider if amount is somewhat close
            if self._config.is_within_amount_tolerance(payment.amount, transaction.amount):
                days_diff = abs(
                    (transaction.transaction_date.date() - payment.payment_date.date()).days
                )
                date_score = max(
                    Decimal("0"), Decimal("1") - Decimal(days_diff) / Decimal(window_days)
                )
                confidence = Decimal("0.6") * date_score

                candidates.append(
                    MatchCandidate(
                        match_type=ReconciliationMatchType.DATE_WINDOW,
                        entity_type="payment_record",
                        entity_id=payment.id,
                        confidence=confidence,
                        score_breakdown={
                            "date": date_score,
                            "amount": Decimal("0.8"),
                        },
                        explanation=[
                            f"Date match: {days_diff} days from payment date",
                            f"Payment: {payment.payment_number} on {payment.payment_date.date()}",
                        ],
                        metadata={
                            "payment_number": payment.payment_number,
                            "days_difference": days_diff,
                        },
                    )
                )

        # Match obligations by due date
        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.currency == transaction.currency,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.due_date.is_not(None),
                PaymentObligation.due_date >= start_date,
                PaymentObligation.due_date <= end_date,
            )
        ).all()

        for obl in obligations:
            if self._config.is_within_amount_tolerance(obl.outstanding_amount, transaction.amount):
                days_diff = abs((transaction.transaction_date.date() - obl.due_date.date()).days)
                date_score = max(
                    Decimal("0"), Decimal("1") - Decimal(days_diff) / Decimal(window_days)
                )
                confidence = Decimal("0.55") * date_score

                candidates.append(
                    MatchCandidate(
                        match_type=ReconciliationMatchType.DATE_WINDOW,
                        entity_type="payment_obligation",
                        entity_id=obl.id,
                        confidence=confidence,
                        score_breakdown={
                            "date": date_score,
                            "amount": Decimal("0.8"),
                        },
                        explanation=[
                            f"Date match: {days_diff} days from due date",
                            f"Obligation: {obl.obligation_number} due {obl.due_date.date()}",
                        ],
                        metadata={
                            "obligation_number": obl.obligation_number,
                            "days_difference": days_diff,
                        },
                    )
                )

        return candidates

    def _match_counterparty(self, transaction: BankTransaction) -> list[MatchCandidate]:
        """Match by counterparty name using EntityLink."""
        candidates = []

        if not transaction.counterparty_name:
            return candidates

        # Search for payments with similar counterparty
        payments = self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == self._org_id,
                PaymentRecord.currency == transaction.currency,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(
                    [
                        "approved",
                        "initiated",
                        "processing",
                        "authorized",
                        "settled",
                        "partially_settled",
                    ]
                ),
                or_(
                    PaymentRecord.payer_entity_id.is_not(None),
                    PaymentRecord.payee_entity_id.is_not(None),
                ),
            )
        ).all()

        from invoicetruth.entitylink.domain.models import Entity
        from invoicetruth.paymatch.schemas import BankTransactionDirection

        txn_counterparty = transaction.counterparty_name.lower().strip()

        for payment in payments:
            # Get counterparty entity
            entity_id = (
                payment.payee_entity_id
                if transaction.direction == BankTransactionDirection.DEBIT
                else payment.payer_entity_id
            )
            if not entity_id:
                continue

            entity = self._session.get(Entity, entity_id)
            if not entity or entity.is_deleted:
                continue

            # Compare names
            entity_names = [entity.name.lower()]
            entity_names.extend(a.alias.lower() for a in entity.aliases if not a.is_deleted)

            best_similarity = 0.0
            for ent_name in entity_names:
                similarity = self._string_similarity(txn_counterparty, ent_name)
                best_similarity = max(best_similarity, similarity)

            if best_similarity >= 0.7:  # Threshold
                # Check amount compatibility
                if self._config.is_within_amount_tolerance(payment.amount, transaction.amount):
                    confidence = Decimal("0.75") * Decimal(str(best_similarity))
                    candidates.append(
                        MatchCandidate(
                            match_type=ReconciliationMatchType.COUNTERPARTY,
                            entity_type="payment_record",
                            entity_id=payment.id,
                            confidence=confidence,
                            score_breakdown={
                                "counterparty": Decimal(str(best_similarity)),
                                "amount": Decimal("0.8"),
                            },
                            explanation=[
                                f"Counterparty match: {best_similarity:.0%} similarity",
                                f"Transaction: {transaction.counterparty_name}",
                                f"Payment entity: {entity.name}",
                            ],
                            metadata={
                                "payment_number": payment.payment_number,
                                "entity_name": entity.name,
                                "similarity": best_similarity,
                            },
                        )
                    )

        # Match obligations by counterparty
        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.currency == transaction.currency,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.counterparty_entity_id.is_not(None),
            )
        ).all()

        for obl in obligations:
            if not obl.counterparty_entity_id:
                continue

            entity = self._session.get(Entity, obl.counterparty_entity_id)
            if not entity or entity.is_deleted:
                continue

            entity_names = [entity.name.lower()]
            entity_names.extend(a.alias.lower() for a in entity.aliases if not a.is_deleted)

            best_similarity = 0.0
            for ent_name in entity_names:
                similarity = self._string_similarity(txn_counterparty, ent_name)
                best_similarity = max(best_similarity, similarity)

            if best_similarity >= 0.7:
                if self._config.is_within_amount_tolerance(
                    obl.outstanding_amount, transaction.amount
                ):
                    confidence = Decimal("0.70") * Decimal(str(best_similarity))
                    candidates.append(
                        MatchCandidate(
                            match_type=ReconciliationMatchType.COUNTERPARTY,
                            entity_type="payment_obligation",
                            entity_id=obl.id,
                            confidence=confidence,
                            score_breakdown={
                                "counterparty": Decimal(str(best_similarity)),
                                "amount": Decimal("0.8"),
                            },
                            explanation=[
                                f"Counterparty match: {best_similarity:.0%} similarity",
                                f"Transaction: {transaction.counterparty_name}",
                                f"Obligation counterparty: {entity.name}",
                            ],
                            metadata={
                                "obligation_number": obl.obligation_number,
                                "entity_name": entity.name,
                                "similarity": best_similarity,
                            },
                        )
                    )

        return candidates

    def _match_fuzzy_reference(self, transaction: BankTransaction) -> list[MatchCandidate]:
        """Match by fuzzy reference (partial UTR, invoice number in description)."""
        candidates = []

        if not transaction.transaction_reference and not transaction.description:
            return candidates

        search_text = " ".join(
            filter(
                None,
                [
                    transaction.transaction_reference,
                    transaction.description,
                ],
            )
        ).upper()

        # Look for payment records with references contained in transaction
        payments = self._session.scalars(
            select(PaymentRecord).where(
                PaymentRecord.organization_id == self._org_id,
                PaymentRecord.currency == transaction.currency,
                PaymentRecord.is_deleted.is_(False),
                PaymentRecord.status.in_(
                    [
                        "approved",
                        "initiated",
                        "processing",
                        "authorized",
                    ]
                ),
                PaymentRecord.external_reference_normalized.is_not(None),
            )
        ).all()

        for payment in payments:
            if not payment.external_reference_normalized:
                continue

            # Check if payment reference appears in transaction
            if payment.external_reference_normalized in search_text:
                similarity = len(payment.external_reference_normalized) / max(len(search_text), 1)
                if similarity >= self._config.fuzzy_reference_threshold:
                    confidence = Decimal("0.70") * Decimal(str(similarity))
                    candidates.append(
                        MatchCandidate(
                            match_type=ReconciliationMatchType.FUZZY_REFERENCE,
                            entity_type="payment_record",
                            entity_id=payment.id,
                            confidence=confidence,
                            score_breakdown={
                                "reference": Decimal(str(similarity)),
                            },
                            explanation=[
                                (
                                    f"Fuzzy reference match: "
                                    f"{payment.external_reference_normalized} found "
                                    f"in transaction"
                                ),
                                f"Similarity: {similarity:.0%}",
                            ],
                            metadata={
                                "payment_number": payment.payment_number,
                                "matched_reference": payment.external_reference_normalized,
                            },
                        )
                    )

        # Check obligations
        obligations = self._session.scalars(
            select(PaymentObligation).where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.currency == transaction.currency,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.obligation_number_normalized.is_not(None),
            )
        ).all()

        for obl in obligations:
            if obl.obligation_number_normalized in search_text:
                similarity = len(obl.obligation_number_normalized) / max(len(search_text), 1)
                if similarity >= self._config.fuzzy_reference_threshold:
                    confidence = Decimal("0.65") * Decimal(str(similarity))
                    candidates.append(
                        MatchCandidate(
                            match_type=ReconciliationMatchType.FUZZY_REFERENCE,
                            entity_type="payment_obligation",
                            entity_id=obl.id,
                            confidence=confidence,
                            score_breakdown={
                                "reference": Decimal(str(similarity)),
                            },
                            explanation=[
                                (
                                    f"Fuzzy obligation reference match: "
                                    f"{obl.obligation_number_normalized} found in "
                                    f"transaction"
                                ),
                            ],
                            metadata={
                                "obligation_number": obl.obligation_number,
                            },
                        )
                    )

        return candidates

    def _combine_candidates(self, candidates: list[MatchCandidate]) -> list[MatchCandidate]:
        """Combine duplicate candidates (same entity) by taking highest confidence."""
        combined = {}

        for cand in candidates:
            key = (cand.entity_type, cand.entity_id)
            if key not in combined or cand.confidence > combined[key].confidence:
                combined[key] = cand

        return list(combined.values())

    def _determine_status(
        self,
        best: MatchCandidate | None,
        all_candidates: list[MatchCandidate],
    ) -> ReconciliationStatus:
        """Determine reconciliation status from candidates."""
        if not best:
            return ReconciliationStatus.UNMATCHED

        if best.confidence >= self._config.auto_match_threshold:
            # Check for competing high-confidence candidates
            high_conf = [
                c for c in all_candidates if c.confidence >= self._config.auto_match_threshold
            ]
            if len(high_conf) > 1:
                return ReconciliationStatus.EXCEPTION  # Multiple strong matches
            return ReconciliationStatus.AUTO_MATCHED

        if best.confidence >= self._config.suggest_match_threshold:
            return ReconciliationStatus.SUGGESTED

        if best.confidence >= self._config.manual_review_threshold:
            return ReconciliationStatus.MANUAL_REVIEW

        return ReconciliationStatus.UNMATCHED

    def _string_similarity(self, s1: str, s2: str) -> float:
        """Calculate string similarity (Jaro-Winkler-like)."""
        # Simple implementation - in production use jellyfish or similar
        if s1 == s2:
            return 1.0
        if not s1 or not s2:
            return 0.0

        # Check substring
        if s1 in s2 or s2 in s1:
            return 0.8

        # Word overlap
        words1 = set(s1.split())
        words2 = set(s2.split())
        if words1 and words2:
            overlap = len(words1 & words2) / len(words1 | words2)
            return 0.5 + overlap * 0.3

        # Character overlap
        chars1 = set(s1)
        chars2 = set(s2)
        if chars1 and chars2:
            return len(chars1 & chars2) / len(chars1 | chars2) * 0.5

        return 0.0


class MultiInvoiceMatcher:
    """Handle complex multi-payment / multi-invoice scenarios."""

    def __init__(self, session: Session, organization_id: UUID, config=None):
        self._session = session
        self._org_id = organization_id
        self._config = config or get_paymatch_config()

    def find_allocation_plan(
        self,
        transaction: BankTransaction,
        max_combinations: int = 10,
    ) -> list[dict[str, Any]]:
        """Find possible allocation plans for a transaction across multiple obligations."""
        # Get all outstanding obligations for this currency/counterparty
        obligations = self._session.scalars(
            select(PaymentObligation)
            .where(
                PaymentObligation.organization_id == self._org_id,
                PaymentObligation.currency == transaction.currency,
                PaymentObligation.is_deleted.is_(False),
                PaymentObligation.status.in_(["open", "partially_paid"]),
                PaymentObligation.outstanding_amount > 0,
            )
            .order_by(PaymentObligation.due_date.asc().nullslast())
        ).all()

        if not obligations:
            return []

        plans = []
        target_amount = transaction.amount

        # Try single obligation matches first
        for obl in obligations:
            if self._config.is_within_amount_tolerance(obl.outstanding_amount, target_amount):
                plans.append(
                    {
                        "type": "single",
                        "allocations": [
                            {"obligation_id": obl.id, "amount": obl.outstanding_amount}
                        ],
                        "total_matched": obl.outstanding_amount,
                        "residual": target_amount - obl.outstanding_amount,
                        "confidence": Decimal("0.9")
                        if target_amount == obl.outstanding_amount
                        else Decimal("0.75"),
                    }
                )

        # Try two-obligation combinations
        if len(plans) < max_combinations:
            for i, obl1 in enumerate(obligations):
                for obl2 in obligations[i + 1 :]:
                    combined = obl1.outstanding_amount + obl2.outstanding_amount
                    if self._config.is_within_amount_tolerance(combined, target_amount):
                        plans.append(
                            {
                                "type": "dual",
                                "allocations": [
                                    {"obligation_id": obl1.id, "amount": obl1.outstanding_amount},
                                    {"obligation_id": obl2.id, "amount": obl2.outstanding_amount},
                                ],
                                "total_matched": combined,
                                "residual": target_amount - combined,
                                "confidence": Decimal("0.75"),
                            }
                        )

        # Try partial allocations (one payment covers part of multiple)
        # This is more complex - would use knapsack/optimization
        # Simplified: find obligations that sum close to target
        if len(plans) < max_combinations and len(obligations) > 2:
            plan = self._knapsack_allocation(obligations, target_amount)
            if plan:
                plans.append(plan)

        # Sort by confidence and residual
        plans.sort(key=lambda p: (-p["confidence"], abs(p["residual"])))
        return plans[:max_combinations]

    def _knapsack_allocation(
        self,
        obligations: list[PaymentObligation],
        target: Decimal,
    ) -> dict[str, Any] | None:
        """Simple greedy allocation - find best subset sum."""
        # Sort by outstanding amount descending
        sorted_obls = sorted(obligations, key=lambda o: o.outstanding_amount, reverse=True)

        best_combo = None
        best_diff = target
        Decimal("0")

        # Try greedy from largest
        for start_idx in range(min(5, len(sorted_obls))):
            combo = []
            total = Decimal("0")
            for obl in sorted_obls[start_idx:]:
                if total + obl.outstanding_amount <= target * Decimal("1.02"):  # 2% over
                    combo.append(obl)
                    total += obl.outstanding_amount

            diff = abs(target - total)
            if diff < best_diff:
                best_diff = diff
                best_combo = combo

        if best_combo and self._config.is_within_amount_tolerance(
            sum(o.outstanding_amount for o in best_combo), target
        ):
            return {
                "type": "multi",
                "allocations": [
                    {"obligation_id": o.id, "amount": o.outstanding_amount} for o in best_combo
                ],
                "total_matched": sum(o.outstanding_amount for o in best_combo),
                "residual": target - sum(o.outstanding_amount for o in best_combo),
                "confidence": Decimal("0.65"),
            }

        return None


class ReconciliationDecisionEngine:
    """Make authoritative reconciliation decisions based on matches."""

    def __init__(self, session: Session, organization_id: UUID, config=None):
        self._session = session
        self._org_id = organization_id
        self._config = config or get_paymatch_config()
        self._matcher = MatchingEngine(session, organization_id, config)

    def auto_reconcile_session(self, session_id: UUID) -> dict[str, int]:
        """Run auto-reconciliation for a session."""
        from invoicetruth.paymatch.repository import (
            BankTransactionRepository,
            ReconciliationRepository,
        )

        session = self._session.get(ReconciliationSession, session_id)
        if not session:
            raise ValueError("Session not found")

        txn_repo = BankTransactionRepository(self._session)
        ReconciliationRepository(self._session)

        # Get unreconciled transactions
        transactions = txn_repo.get_unreconciled(
            self._org_id,
            financial_account_id=session.financial_account_id,
        )

        stats = {
            "total": len(transactions),
            "auto_matched": 0,
            "suggested": 0,
            "manual_review": 0,
            "exceptions": 0,
            "unmatched": 0,
        }

        for txn in transactions:
            result = self._matcher.match_transaction(txn, session_id)

            if result.best_candidate:
                # Create match record
                match = ReconciliationMatch(
                    organization_id=self._org_id,
                    reconciliation_session_id=session_id,
                    bank_transaction_id=txn.id,
                    payment_record_id=result.best_candidate.entity_id
                    if result.best_candidate.entity_type == "payment_record"
                    else None,
                    payment_obligation_id=result.best_candidate.entity_id
                    if result.best_candidate.entity_type == "payment_obligation"
                    else None,
                    match_type=result.best_candidate.match_type,
                    confidence=result.best_candidate.confidence,
                    match_details={
                        "explanation": result.best_candidate.explanation,
                        "score_breakdown": {
                            k: str(v) for k, v in result.best_candidate.score_breakdown.items()
                        },
                        "candidates": [
                            {
                                "entity_type": c.entity_type,
                                "entity_id": str(c.entity_id),
                                "confidence": str(c.confidence),
                                "match_type": c.match_type.value,
                            }
                            for c in result.candidates[:5]
                        ],
                    },
                    status=result.status.value,
                    decided_by_user_id=None,
                    decided_at=None,
                )
                self._session.add(match)

                # Update transaction
                if result.status in (
                    ReconciliationStatus.AUTO_MATCHED,
                    ReconciliationStatus.CONFIRMED,
                ):
                    txn.is_reconciled = True
                    if result.best_candidate.entity_type == "payment_record":
                        txn.matched_payment_record_id = result.best_candidate.entity_id
                    else:
                        txn.matched_obligation_id = result.best_candidate.entity_id

                stats[result.status.value] = stats.get(result.status.value, 0) + 1
            else:
                # Create exception
                exception = ReconciliationException(
                    organization_id=self._org_id,
                    reconciliation_session_id=session_id,
                    bank_transaction_id=txn.id,
                    exception_type="no_match",
                    exception_reason="No matching payment or obligation found above threshold",
                    suggested_resolution="manual_review",
                )
                self._session.add(exception)
                stats["exceptions"] += 1

        # Update session stats
        session.total_transactions = stats["total"]
        session.matched_count = stats.get("auto_matched", 0) + stats.get("confirmed", 0)
        session.partial_count = stats.get("suggested", 0) + stats.get("manual_review", 0)
        session.unmatched_count = stats.get("unmatched", 0)
        session.exception_count = stats.get("exceptions", 0)
        session.status = "completed"
        session.completed_at = datetime.now(UTC)

        self._session.flush()
        return stats

    def confirm_match(
        self,
        match_id: UUID,
        user_id: UUID,
        notes: str | None = None,
    ) -> ReconciliationMatch:
        """Confirm a suggested match."""
        match = self._session.get(ReconciliationMatch, match_id)
        if not match:
            raise ValueError("Match not found")

        if match.status not in ("suggested", "manual_review", "exception"):
            raise ValueError(f"Cannot confirm match in status: {match.status}")

        from invoicetruth.paymatch.domain.models import (
            ReconciliationDecision,
            ReconciliationDecisionType,
        )

        match.status = "confirmed"
        match.decided_by_user_id = user_id
        match.decided_at = datetime.now(UTC)

        # Create decision record
        decision = ReconciliationDecision(
            organization_id=self._org_id,
            reconciliation_match_id=match_id,
            decision=ReconciliationDecisionType.MATCHED.value,
            notes=notes,
            decided_by_user_id=user_id,
        )
        self._session.add(decision)

        # Update transaction
        txn = self._session.get(BankTransaction, match.bank_transaction_id)
        if txn:
            txn.is_reconciled = True
            if match.payment_record_id:
                txn.matched_payment_record_id = match.payment_record_id
            if match.payment_obligation_id:
                txn.matched_obligation_id = match.payment_obligation_id
            txn.match_confidence = match.confidence
            txn.match_method = "manual"

        self._session.flush()
        return match

    def reject_match(
        self,
        match_id: UUID,
        user_id: UUID,
        notes: str | None = None,
    ) -> ReconciliationMatch:
        """Reject a match."""
        match = self._session.get(ReconciliationMatch, match_id)
        if not match:
            raise ValueError("Match not found")

        from invoicetruth.paymatch.domain.models import (
            ReconciliationDecision,
            ReconciliationDecisionType,
        )

        match.status = "rejected"
        match.decided_by_user_id = user_id
        match.decided_at = datetime.now(UTC)

        decision = ReconciliationDecision(
            organization_id=self._org_id,
            reconciliation_match_id=match_id,
            decision=ReconciliationDecisionType.UNMATCHED.value,
            notes=notes,
            decided_by_user_id=user_id,
        )
        self._session.add(decision)

        self._session.flush()
        return match

    def create_exception(
        self,
        transaction_id: UUID,
        session_id: UUID,
        exception_type: str,
        reason: str,
        suggested_resolution: str,
    ) -> ReconciliationException:
        """Create a reconciliation exception for manual investigation."""
        exception = ReconciliationException(
            organization_id=self._org_id,
            reconciliation_session_id=session_id,
            bank_transaction_id=transaction_id,
            exception_type=exception_type,
            exception_reason=reason,
            suggested_resolution=suggested_resolution,
        )
        self._session.add(exception)
        self._session.flush()
        return exception


# High-level orchestration function
def run_reconciliation(
    session: Session,
    organization_id: UUID,
    financial_account_id: UUID,
    period_start: datetime,
    period_end: datetime,
    user_id: UUID,
    matching_config: dict | None = None,
) -> ReconciliationSession:
    """Run a complete reconciliation session."""
    from invoicetruth.paymatch.repository import ReconciliationRepository

    recon_repo = ReconciliationRepository(session)

    # Create session
    recon_session = ReconciliationSession(
        organization_id=organization_id,
        financial_account_id=financial_account_id,
        statement_period_start=period_start,
        statement_period_end=period_end,
        status="pending",
        matching_config=matching_config or {},
        created_by_user_id=user_id,
    )
    recon_session = recon_repo.create_session(recon_session)

    # Run engine
    engine = ReconciliationDecisionEngine(session, organization_id)
    engine.auto_reconcile_session(recon_session.id)

    return recon_session
