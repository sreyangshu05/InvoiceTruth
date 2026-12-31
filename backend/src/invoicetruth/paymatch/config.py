"""PayMatch configuration schema.

P11-004 — Financial Account & Configuration

Defines all configurable business rules and tolerances for payment processing
and financial reconciliation.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class PayMatchConfig(BaseModel):
    """Configuration for PayMatch payment processing and reconciliation.

    All monetary values use Decimal with explicit precision.
    """

    # Payment Obligation Rules
    auto_create_obligation_from_verified_invoice: bool = True
    require_approval_above_amount: Decimal = Field(
        default=Decimal("10000"),
        ge=Decimal("0"),
        description="Amount threshold requiring approval",
    )

    # Approval thresholds (amount -> required approvers)
    approval_thresholds: dict[Decimal, int] = Field(
        default_factory=lambda: {
            Decimal("10000"): 1,
            Decimal("50000"): 2,
            Decimal("100000"): 3,
        },
        description="Amount thresholds to required approver count",
    )

    # Payment Matching Tolerances
    exact_amount_tolerance: Decimal = Field(
        default=Decimal("0.01"),
        ge=Decimal("0"),
        description="Exact amount tolerance (e.g., 1 cent)",
    )
    partial_payment_tolerance_pct: Decimal = Field(
        default=Decimal("0.02"),
        ge=Decimal("0"),
        le=Decimal("1"),
        description="Partial payment tolerance as percentage (e.g., 2%)",
    )
    fx_tolerance_pct: Decimal = Field(
        default=Decimal("0.015"),
        ge=Decimal("0"),
        le=Decimal("1"),
        description="FX rate tolerance as percentage (e.g., 1.5%)",
    )
    fee_tolerance_pct: Decimal = Field(
        default=Decimal("0.05"),
        ge=Decimal("0"),
        le=Decimal("1"),
        description="Fee tolerance as percentage (e.g., 5%)",
    )

    # Date Matching Windows
    payment_date_window_days: int = Field(
        default=7,
        ge=0,
        le=365,
        description="Payment date matching window in days",
    )
    value_date_window_days: int = Field(
        default=3,
        ge=0,
        le=365,
        description="Value date matching window in days",
    )

    # Payment Matching Options
    allow_partial_payment: bool = True
    allow_multiple_payments_per_invoice: bool = True
    allow_one_payment_multiple_invoices: bool = True
    require_reference_match: bool = False
    fuzzy_reference_threshold: float = Field(
        default=0.85,
        ge=0.0,
        le=1.0,
        description="Fuzzy reference matching threshold",
    )

    # Matching Weights (must sum to 1.0)
    amount_weight: float = Field(default=0.4, ge=0.0, le=1.0)
    reference_weight: float = Field(default=0.3, ge=0.0, le=1.0)
    counterparty_weight: float = Field(default=0.2, ge=0.0, le=1.0)
    date_weight: float = Field(default=0.1, ge=0.0, le=1.0)

    # Confidence Thresholds
    auto_match_threshold: float = Field(default=0.95, ge=0.0, le=1.0)
    suggest_match_threshold: float = Field(default=0.85, ge=0.0, le=1.0)
    manual_review_threshold: float = Field(default=0.70, ge=0.0, le=1.0)

    # Settlement
    require_settlement_evidence: bool = True
    settlement_grace_days: int = Field(default=3, ge=0, le=90)

    # Fees
    default_fee_handling: Literal["separate_line_item", "reduce_principal"] = "separate_line_item"
    max_fee_pct: Decimal = Field(default=Decimal("0.05"), ge=Decimal("0"), le=Decimal("1"))

    # Refunds/Reversals
    refund_approval_required_above: Decimal = Field(default=Decimal("5000"), ge=Decimal("0"))
    chargeback_notification_days: int = Field(default=30, ge=0, le=365)

    # Unidentified Transactions
    auto_categorize_unknown: bool = True
    unidentified_retention_days: int = Field(default=90, ge=0, le=3650)

    # Currencies
    base_currency: str = Field(default="USD", pattern=r"^[A-Z]{3}$")
    supported_currencies: list[str] = Field(default_factory=lambda: ["USD", "EUR", "GBP", "INR"])
    fx_rate_source: Literal["ecb", "fixer", "manual"] = "ecb"

    @field_validator("approval_thresholds", mode="before")
    @classmethod
    def _validate_approval_thresholds(cls, v):
        """Convert string keys to Decimal."""
        if isinstance(v, dict):
            return {Decimal(str(k)): int(val) for k, val in v.items()}
        return v

    @field_validator("supported_currencies", mode="before")
    @classmethod
    def _validate_currencies(cls, v):
        """Ensure currencies are uppercase."""
        if isinstance(v, list):
            return [c.upper() for c in v]
        return v

    @field_validator(
        "amount_weight", "reference_weight", "counterparty_weight", "date_weight", mode="after"
    )
    @classmethod
    def _validate_weights_sum(cls, v, info):
        """Ensure weights sum to 1.0 (approximately)."""
        # Only validate when all weights are present
        if info.field_name == "date_weight":
            weights = [
                info.data.get("amount_weight", 0.4),
                info.data.get("reference_weight", 0.3),
                info.data.get("counterparty_weight", 0.2),
                v,
            ]
            total = sum(weights)
            if abs(total - 1.0) > 0.001:
                raise ValueError(f"Matching weights must sum to 1.0, got {total:.3f}")
        return v

    def get_required_approvers(self, amount: Decimal) -> int:
        """Get required approver count for a given amount.

        Returns the approvers for the highest threshold that the amount meets or exceeds.
        """
        required = 0
        for threshold, approvers in sorted(self.approval_thresholds.items()):
            if amount >= threshold:
                required = approvers
        return required

    def is_auto_match(self, confidence: float) -> bool:
        """Check if confidence qualifies for auto-match."""
        return confidence >= self.auto_match_threshold

    def is_suggested_match(self, confidence: float) -> bool:
        """Check if confidence qualifies as suggested match."""
        return confidence >= self.suggest_match_threshold

    def requires_manual_review(self, confidence: float) -> bool:
        """Check if confidence requires manual review."""
        return confidence >= self.manual_review_threshold

    def is_within_amount_tolerance(self, expected: Decimal, actual: Decimal) -> bool:
        """Check if actual amount is within tolerance of expected."""
        diff = abs(expected - actual)
        if expected == 0:
            return diff <= self.exact_amount_tolerance
        tolerance = max(self.exact_amount_tolerance, expected * self.partial_payment_tolerance_pct)
        return diff <= tolerance

    def is_within_fx_tolerance(self, expected: Decimal, actual: Decimal, rate: Decimal) -> bool:
        """Check if FX converted amount is within tolerance."""
        converted = expected * rate
        diff = abs(converted - actual)
        if converted == 0:
            return diff <= self.exact_amount_tolerance
        tolerance = max(self.exact_amount_tolerance, converted * self.fx_tolerance_pct)
        return diff <= tolerance

    def is_within_fee_tolerance(self, expected: Decimal, actual: Decimal) -> bool:
        """Check if amount difference is within fee tolerance."""
        diff = abs(expected - actual)
        if expected == 0:
            return diff <= self.exact_amount_tolerance
        tolerance = max(self.exact_amount_tolerance, expected * self.fee_tolerance_pct)
        return diff <= tolerance


# Global settings instance (populated by get_paymatch_config)
_paymatch_config: PayMatchConfig | None = None


def get_paymatch_config() -> PayMatchConfig:
    """Get the global PayMatch configuration."""
    global _paymatch_config
    if _paymatch_config is None:
        _paymatch_config = PayMatchConfig()
    return _paymatch_config


def set_paymatch_config(config: PayMatchConfig) -> None:
    """Set the global PayMatch configuration (for testing)."""
    global _paymatch_config
    _paymatch_config = config
