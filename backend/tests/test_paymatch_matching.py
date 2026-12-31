"""Tests for PayMatch matching engine configuration and logic.

P11-019 through P11-027 — Matching engine configuration tests.
Database-dependent tests run in integration test suite.
"""

from __future__ import annotations

from decimal import Decimal
from uuid import uuid4

import pytest

from invoicetruth.paymatch.config import PayMatchConfig, set_paymatch_config
from invoicetruth.paymatch.matching import (
    MatchAlgorithm,
    MatchCandidate,
    MatchResult,
)
from invoicetruth.paymatch.schemas import (
    ReconciliationMatchType,
    ReconciliationStatus,
)


@pytest.fixture
def test_config():
    """Test configuration with known thresholds."""
    config = PayMatchConfig(
        exact_amount_tolerance=Decimal("0.01"),
        partial_payment_tolerance_pct=Decimal("0.02"),
        payment_date_window_days=7,
        auto_match_threshold=0.95,
        suggest_match_threshold=0.85,
        manual_review_threshold=0.70,
        amount_weight=0.4,
        reference_weight=0.3,
        counterparty_weight=0.2,
        date_weight=0.1,
    )
    set_paymatch_config(config)
    yield config
    # Reset to default
    set_paymatch_config(PayMatchConfig())


class TestMatchAlgorithm:
    """Test MatchAlgorithm enum."""

    def test_algorithm_values(self):
        assert MatchAlgorithm.EXACT_REFERENCE.value == "exact_reference"
        assert MatchAlgorithm.AMOUNT_CURRENCY.value == "amount_currency"
        assert MatchAlgorithm.DATE_WINDOW.value == "date_window"
        assert MatchAlgorithm.COUNTERPARTY.value == "counterparty"
        assert MatchAlgorithm.COMPOSITE.value == "composite"
        assert MatchAlgorithm.FUZZY_REFERENCE.value == "fuzzy_reference"


class TestMatchCandidate:
    """Test MatchCandidate dataclass."""

    def test_creation(self):
        candidate = MatchCandidate(
            match_type=ReconciliationMatchType.EXACT_REFERENCE,
            entity_type="payment_record",
            entity_id=uuid4(),
            confidence=Decimal("0.95"),
            score_breakdown={"reference": Decimal("1.0"), "amount": Decimal("0.8")},
            explanation=["Exact reference match", "Amount within tolerance"],
            metadata={"payment_number": "PAY-001"},
        )

        assert candidate.match_type == ReconciliationMatchType.EXACT_REFERENCE
        assert candidate.entity_type == "payment_record"
        assert candidate.confidence == Decimal("0.95")
        assert candidate.score_breakdown["reference"] == Decimal("1.0")
        assert len(candidate.explanation) == 2


class TestMatchResult:
    """Test MatchResult dataclass."""

    def test_creation(self):
        candidate = MatchCandidate(
            match_type=ReconciliationMatchType.AMOUNT_CURRENCY,
            entity_type="payment_obligation",
            entity_id=uuid4(),
            confidence=Decimal("0.85"),
            score_breakdown={"amount": Decimal("1.0")},
            explanation=["Amount match"],
        )

        result = MatchResult(
            transaction_id=uuid4(),
            candidates=[candidate],
            best_candidate=candidate,
            status=ReconciliationStatus.SUGGESTED,
            requires_review=True,
        )

        assert result.transaction_id is not None
        assert len(result.candidates) == 1
        assert result.best_candidate == candidate
        assert result.status == ReconciliationStatus.SUGGESTED
        assert result.requires_review is True


class TestConfiguration:
    """Test matching configuration."""

    def test_config_thresholds(self, test_config):
        """Test configuration threshold methods."""
        # Default thresholds: 10000->1, 50000->2, 100000->3
        assert test_config.get_required_approvers(Decimal("5000")) == 0
        assert test_config.get_required_approvers(Decimal("10000")) == 1
        assert test_config.get_required_approvers(Decimal("50000")) == 2  # >= 50000
        assert test_config.get_required_approvers(Decimal("100000")) == 3

        assert test_config.is_auto_match(0.96) is True
        assert test_config.is_auto_match(0.94) is False

        assert test_config.is_suggested_match(0.90) is True
        assert test_config.is_suggested_match(0.80) is False

        assert test_config.requires_manual_review(0.80) is True
        assert test_config.requires_manual_review(0.60) is False

    def test_amount_tolerance(self, test_config):
        """Test amount tolerance checking."""
        # Exact match
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1000.00")) is True
        )
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1000.01")) is True
        )  # 1 cent

        # Within 2% tolerance: max(0.01, 1000*0.02) = max(0.01, 20) = 20
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1010.00")) is True
        )  # 1% diff = 10 < 20
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1020.00")) is True
        )  # 2% diff = 20 <= 20
        assert (
            test_config.is_within_amount_tolerance(Decimal("1000.00"), Decimal("1020.01")) is False
        )  # > 2%

        # Small amounts use exact tolerance
        assert (
            test_config.is_within_amount_tolerance(Decimal("0.50"), Decimal("0.51")) is True
        )  # 1 cent

    def test_fx_tolerance(self, test_config):
        """Test FX tolerance."""
        # 1.5% tolerance: max(0.01, 1000*0.015) = max(0.01, 15) = 15
        assert (
            test_config.is_within_fx_tolerance(
                Decimal("1000.00"), Decimal("1015.00"), Decimal("1.0")
            )
            is True
        )  # 1.5%
        assert (
            test_config.is_within_fx_tolerance(
                Decimal("1000.00"), Decimal("1020.00"), Decimal("1.0")
            )
            is False
        )  # 2%

    def test_fee_tolerance(self, test_config):
        """Test fee tolerance."""
        # 5% tolerance: max(0.01, 1000*0.05) = max(0.01, 50) = 50
        assert (
            test_config.is_within_fee_tolerance(Decimal("1000.00"), Decimal("1050.00")) is True
        )  # 5%
        assert (
            test_config.is_within_fee_tolerance(Decimal("1000.00"), Decimal("1060.00")) is False
        )  # 6%

    def test_weights_validation(self):
        """Test that weights must sum to 1.0."""
        with pytest.raises(ValueError, match="weights must sum to 1.0"):
            PayMatchConfig(
                amount_weight=0.5,
                reference_weight=0.3,
                counterparty_weight=0.2,
                date_weight=0.1,  # Sum = 1.1
            )

    def test_currency_validation(self, test_config):
        """Test currency handling."""
        assert test_config.base_currency == "USD"
        assert "USD" in test_config.supported_currencies
        assert "EUR" in test_config.supported_currencies


class TestMatchingEngineLogic:
    """Test matching engine logic (without database)."""

    def test_string_similarity_exact(self):
        """Test exact string match."""
        from invoicetruth.paymatch.matching import MatchingEngine

        # Create a mock session (won't be used for this test)
        class MockSession:
            pass

        engine = MatchingEngine(MockSession(), uuid4())

        # Exact match
        assert engine._string_similarity("Test Supplier", "Test Supplier") == 1.0

        # Substring
        assert engine._string_similarity("Test", "Test Supplier") == 0.8
        assert engine._string_similarity("Supplier", "Test Supplier") == 0.8

    def test_string_similarity_partial(self):
        """Test partial string match."""
        from invoicetruth.paymatch.matching import MatchingEngine

        class MockSession:
            pass

        engine = MatchingEngine(MockSession(), uuid4())

        # Word overlap - "ABC" is common, "Corp" vs "Corporation" - substring match triggers 0.8
        sim = engine._string_similarity("ABC Corp", "ABC Corporation")
        assert sim >= 0.8  # Substring match

        # Character overlap - "est" common, 3/4 chars = 0.75 * 0.5 = 0.375... wait
        # Actually: chars in "Test" = {T,e,s,t}, "Best" = {B,e,s,t}, intersection = {e,s,t} = 3,
        # union = {T,B,e,s,t} = 5
        # 3/5 = 0.6 * 0.5 = 0.3
        sim = engine._string_similarity("Test", "Best")
        assert 0 < sim <= 0.5

    def test_string_similarity_empty(self):
        """Test empty string handling."""
        from invoicetruth.paymatch.matching import MatchingEngine

        class MockSession:
            pass

        engine = MatchingEngine(MockSession(), uuid4())

        assert engine._string_similarity("", "Test") == 0.0
        assert engine._string_similarity("Test", "") == 0.0
        # Empty vs empty returns 1.0 (exact match)
        assert engine._string_similarity("", "") == 1.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
