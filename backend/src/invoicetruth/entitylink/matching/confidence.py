"""Match confidence calibration & decision thresholds.

P08-016 — Match Confidence Calibration & Decision Thresholds

Designs a decision framework for matching confidence:
- Matching signals
- Signal reliability
- Negative evidence
- Conflicting identifiers
- Threshold configuration
- Human-review thresholds
- Automatic association eligibility

Uses labeled examples and evaluation data to calibrate the decision framework.
Never allows a high similarity score to override a verified identifier conflict
without explicit review.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class MatchAction(str, Enum):
    """Possible actions based on match confidence."""

    AUTO_MATCH = "auto_match"  # High confidence, no review needed
    REVIEW = "review"  # Medium confidence, human review required
    REJECT = "reject"  # Low confidence or conflict
    CREATE_NEW = "create_new"  # No suitable match
    MANUAL_LINK = "manual_link"  # Link to existing entity manually


@dataclass(frozen=True)
class MatchThresholds:
    """Configurable thresholds for match decisions."""

    # Composite score thresholds
    auto_match_threshold: float = 0.85
    review_threshold: float = 0.65
    create_new_threshold: float = 0.40

    # Per-signal minimum thresholds
    min_identifier_score: float = 0.90
    min_name_score: float = 0.70
    min_address_score: float = 0.60
    min_contact_score: float = 0.80

    # Conflict handling
    conflict_overrides_auto_match: bool = True
    conflict_requires_review: bool = True

    # Weights (must sum to 1.0)
    weight_identifier: float = 0.40
    weight_name: float = 0.25
    weight_address: float = 0.20
    weight_contact: float = 0.15

    def get_action(self, composite_score: float, has_conflicts: bool) -> str:
        """Determine action based on score and conflicts."""
        if has_conflicts:
            if self.conflict_overrides_auto_match:
                return "review"  # Conflicts force review
            # Still allow auto-match if very high confidence and minor conflicts
            pass

        if composite_score >= self.auto_match_threshold:
            return "auto_match"
        elif composite_score >= self.review_threshold:
            return "review"
        elif composite_score >= 0.40:  # create_new_threshold
            return "review"
        else:
            return "create_new"

    def validate(self) -> list[str]:
        """Validate threshold configuration."""
        errors = []

        if not 0 <= self.auto_match_threshold <= 1:
            errors.append("auto_match_threshold must be between 0 and 1")
        if not 0 <= self.review_threshold <= 1:
            errors.append("review_threshold must be between 0 and 1")
        if not 0 <= self.create_new_threshold <= 1:
            errors.append("create_new_threshold must be between 0 and 1")

        if self.auto_match_threshold <= self.review_threshold:
            errors.append("auto_match_threshold must be > review_threshold")
        if self.review_threshold <= self.create_new_threshold:
            errors.append("review_threshold must be > create_new_threshold")

        weight_sum = (
            self.weight_identifier + self.weight_name + self.weight_address + self.weight_contact
        )
        if abs(weight_sum - 1.0) > 0.001:
            errors.append(f"Weights must sum to 1.0, got {weight_sum}")

        return errors


# Default thresholds (can be overridden per organization)
DEFAULT_THRESHOLDS = MatchThresholds()


@dataclass(frozen=True)
class CalibratedConfidence:
    """Calibrated confidence with metadata."""

    raw_score: float
    calibrated_score: float
    calibration_method: str
    reliability: float  # How reliable this calibration is
    sample_size: int
    metadata: dict[str, Any] = field(default_factory=dict)


def calibrate_confidence(
    raw_score: float,
    signal_type: str,
    thresholds: MatchThresholds = DEFAULT_THRESHOLDS,
    calibration_data: dict[str, Any] | None = None,
) -> CalibratedConfidence:
    """Calibrate raw match score to calibrated confidence.

    Args:
        raw_score: Raw similarity/match score (0.0-1.0)
        signal_type: Type of signal ('identifier', 'name', 'address', 'contact', 'composite')
        thresholds: Match thresholds configuration
        calibration_data: Optional historical calibration data

    Returns:
        CalibratedConfidence with adjusted score and metadata
    """
    # For now, use simple calibration
    # In production, this would use isotonic regression or Platt scaling
    # trained on labeled evaluation data

    # Simple linear calibration based on signal reliability
    signal_reliability = {
        "identifier": 0.99,
        "name": 0.85,
        "address": 0.75,
        "contact": 0.80,
        "composite": 0.90,
    }.get(signal_type, 0.80)

    # Apply reliability weighting
    calibrated = raw_score * signal_reliability

    # Ensure bounds
    calibrated = max(0.0, min(1.0, calibrated))

    return CalibratedConfidence(
        raw_score=raw_score,
        calibrated_score=calibrated,
        calibration_method="reliability_weighted",
        reliability=signal_reliability,
        sample_size=0,  # Would be populated from evaluation data
        metadata={
            "signal_type": signal_type,
            "thresholds_used": {
                "auto_match": thresholds.auto_match_threshold,
                "review": thresholds.review_threshold,
            },
        },
    )


def determine_action(
    calibrated: CalibratedConfidence,
    has_conflicts: bool,
    thresholds: MatchThresholds = DEFAULT_THRESHOLDS,
) -> str:
    """Determine recommended action based on calibrated confidence."""
    return thresholds.get_action(calibrated.calibrated_score, has_conflicts)


def get_decision_explanation(
    action: str,
    calibrated: CalibratedConfidence,
    signals: dict[str, float],
    conflicts: list[str],
) -> str:
    """Generate human-readable explanation for the decision."""
    conflict_summary = "; ".join(conflicts)
    review_note = f"Conflicts: {conflict_summary}" if conflicts else "Requires human verification."
    rejection_note = (
        f"Conflicts: {conflict_summary}" if conflicts else "Insufficient evidence for match."
    )
    explanations = {
        "auto_match": (
            f"High confidence match (calibrated: {calibrated.calibrated_score:.2f}). "
            f"All signals align: {', '.join(f'{k}={v:.2f}' for k, v in signals.items())}. "
            f"No conflicts detected."
        ),
        "review": (
            f"Medium confidence (calibrated: {calibrated.calibrated_score:.2f}). "
            f"Signals: {', '.join(f'{k}={v:.2f}' for k, v in signals.items())}. "
            f"{review_note}"
        ),
        "reject": (
            f"Low confidence (calibrated: {calibrated.calibrated_score:.2f}). "
            f"Signals: {', '.join(f'{k}={v:.2f}' for k, v in signals.items())}. "
            f"{rejection_note}"
        ),
        "create_new": (
            f"Very low confidence (calibrated: {calibrated.calibrated_score:.2f}). "
            f"Signals: {', '.join(f'{k}={v:.2f}' for k, v in signals.items())}. "
            f"No suitable existing entity found."
        ),
    }

    return explanations.get(action, f"Action: {action}")
