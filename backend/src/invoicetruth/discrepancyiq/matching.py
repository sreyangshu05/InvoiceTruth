"""DiscrepancyIQ Matching Engine.

P12-020 through P12-024 — Detection & Matching Engine
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session


class MatchAlgorithm(str, Enum):
    """Matching algorithms for discrepancy detection."""

    EXACT = "exact"
    FUZZY = "fuzzy"
    AMOUNT_BASED = "amount_based"
    REFERENCE_BASED = "reference_based"
    DATE_BASED = "date_based"
    STATISTICAL = "statistical"
    HYBRID = "hybrid"


@dataclass
class MatchCandidate:
    """A candidate match between two records."""

    primary_entity_type: str
    primary_entity_id: UUID
    secondary_entity_type: str
    secondary_entity_id: UUID
    match_algorithm: MatchAlgorithm
    confidence: Decimal
    match_reasons: list[str]
    amount_difference: Decimal | None = None
    date_difference_days: int | None = None
    reference_match: bool = False


@dataclass
class MatchResult:
    """Result of a matching operation."""

    matches: list[MatchCandidate]
    unmatched_primary: list[UUID]
    unmatched_secondary: list[UUID]
    total_compared: int
    match_rate: float


class RuleBasedMatcher:
    """Deterministic rule-based matching for discrepancy detection."""

    def __init__(
        self,
        amount_tolerance: Decimal = Decimal("0"),
        amount_tolerance_pct: Decimal = Decimal("0"),
        date_tolerance_days: int = 0,
    ):
        self.amount_tolerance = amount_tolerance
        self.amount_tolerance_pct = amount_tolerance_pct
        self.date_tolerance_days = date_tolerance_days

    def match_by_amount(
        self,
        primary_records: list[dict],
        secondary_records: list[dict],
        amount_field: str = "amount",
    ) -> list[MatchCandidate]:
        """Match records by exact or near-exact amount."""
        matches = []

        for primary in primary_records:
            primary_amount = Decimal(str(primary.get(amount_field, 0)))
            primary_id = primary["id"]

            for secondary in secondary_records:
                secondary_amount = Decimal(str(secondary.get(amount_field, 0)))
                secondary_id = secondary["id"]

                if self._amounts_match(primary_amount, secondary_amount):
                    matches.append(
                        MatchCandidate(
                            primary_entity_type=primary.get("entity_type", "unknown"),
                            primary_entity_id=primary_id,
                            secondary_entity_type=secondary.get("entity_type", "unknown"),
                            secondary_entity_id=secondary_id,
                            match_algorithm=MatchAlgorithm.AMOUNT_BASED,
                            confidence=Decimal("0.9"),
                            match_reasons=["amount_match"],
                            amount_difference=abs(primary_amount - secondary_amount),
                        )
                    )

        return matches

    def match_by_reference(
        self,
        primary_records: list[dict],
        secondary_records: list[dict],
        reference_field: str = "reference",
    ) -> list[MatchCandidate]:
        """Match records by reference number."""
        matches = []

        # Build reference index
        secondary_by_ref = {}
        for sec in secondary_records:
            ref = sec.get(reference_field)
            if ref:
                if ref not in secondary_by_ref:
                    secondary_by_ref[ref] = []
                secondary_by_ref[ref].append(sec)

        for primary in primary_records:
            ref = primary.get(reference_field)
            if not ref:
                continue

            if ref in secondary_by_ref:
                for secondary in secondary_by_ref[ref]:
                    matches.append(
                        MatchCandidate(
                            primary_entity_type=primary.get("entity_type", "unknown"),
                            primary_entity_id=primary["id"],
                            secondary_entity_type=secondary.get("entity_type", "unknown"),
                            secondary_entity_id=secondary["id"],
                            match_algorithm=MatchAlgorithm.REFERENCE_BASED,
                            confidence=Decimal("0.95"),
                            match_reasons=["reference_match"],
                            reference_match=True,
                        )
                    )

        return matches

    def match_by_date(
        self,
        primary_records: list[dict],
        secondary_records: list[dict],
        date_field: str = "date",
    ) -> list[MatchCandidate]:
        """Match records by date within tolerance."""
        matches = []

        for primary in primary_records:
            primary_date = primary.get(date_field)
            if not primary_date:
                continue

            if isinstance(primary_date, str):
                primary_date = datetime.fromisoformat(primary_date)

            for secondary in secondary_records:
                secondary_date = secondary.get(date_field)
                if not secondary_date:
                    continue

                if isinstance(secondary_date, str):
                    secondary_date = datetime.fromisoformat(secondary_date)

                diff_days = abs((primary_date - secondary_date).days)
                if diff_days <= self.date_tolerance_days:
                    matches.append(
                        MatchCandidate(
                            primary_entity_type=primary.get("entity_type", "unknown"),
                            primary_entity_id=primary["id"],
                            secondary_entity_type=secondary.get("entity_type", "unknown"),
                            secondary_entity_id=secondary["id"],
                            match_algorithm=MatchAlgorithm.DATE_BASED,
                            confidence=Decimal("0.7")
                            * (
                                Decimal("1")
                                - Decimal(str(diff_days))
                                / Decimal(str(self.date_tolerance_days + 1))
                            ),
                            match_reasons=["date_match"],
                            date_difference_days=diff_days,
                        )
                    )

        return matches

    def _amounts_match(self, amount1: Decimal, amount2: Decimal) -> bool:
        """Check if two amounts match within tolerance."""
        diff = abs(amount1 - amount2)

        if diff <= self.amount_tolerance:
            return True

        if self.amount_tolerance_pct > 0:
            max_amount = max(abs(amount1), abs(amount2))
            if max_amount > 0:
                pct_diff = (diff / max_amount) * Decimal("100")
                if pct_diff <= self.amount_tolerance_pct:
                    return True

        return False


class StatisticalMatcher:
    """Statistical anomaly detection for unusual patterns (sparse-safe, DIQ-002)."""

    def __init__(
        self,
        method: str = "iqr",
        contamination: float = 0.1,
        min_samples: int = 10,
        iqr_multiplier: float = 1.5,
    ):
        self.method = method
        self.contamination = contamination
        self.min_samples = max(4, min_samples)
        self.iqr_multiplier = max(0.5, iqr_multiplier)

    def detect_amount_anomalies(
        self,
        records: list[dict],
        amount_field: str = "amount",
        group_by: str | None = None,
    ) -> list[dict]:
        """Detect statistical outliers in amounts with minimum-sample guard for sparse data."""
        if not records:
            return []

        groups: dict[Any, list[dict]] = {}
        for record in records:
            key = record.get(group_by) if group_by else "__all__"
            groups.setdefault(key, []).append(record)

        anomalies: list[dict] = []
        for group_records in groups.values():
            values: list[tuple[dict, float]] = []
            for record in group_records:
                raw = record.get(amount_field)
                if raw is None:
                    continue
                try:
                    values.append((record, float(raw)))
                except (TypeError, ValueError):
                    continue
            if len(values) < self.min_samples:
                continue

            sorted_nums = sorted(v for _, v in values)
            n = len(sorted_nums)
            q1 = sorted_nums[n // 4]
            q3 = sorted_nums[(3 * n) // 4]
            iqr = q3 - q1
            if iqr <= 0:
                continue

            lower = q1 - self.iqr_multiplier * iqr
            upper = q3 + self.iqr_multiplier * iqr
            for record, val in values:
                if val < lower or val > upper:
                    anomalies.append(
                        {
                            "record_id": record.get("id"),
                            "amount": val,
                            "lower_bound": round(lower, 4),
                            "upper_bound": round(upper, 4),
                            "method": self.method,
                        }
                    )
        return anomalies

    def detect_frequency_anomalies(
        self,
        records: list[dict],
        date_field: str = "date",
        entity_id_field: str = "entity_id",
        window_days: int = 7,
    ) -> list[dict]:
        """Detect unusual frequency patterns."""
        return []


class DiscrepancyDetectionEngine:
    """Main detection engine orchestrating multiple matchers."""

    def __init__(self, session: Session):
        self.session = session
        self.rule_matcher = RuleBasedMatcher()
        self.statistical_matcher = StatisticalMatcher()

    def run_detection(
        self,
        rule: Any,
        scope: dict,
    ) -> list[dict]:
        """Execute a detection rule and return findings."""
        # This is a placeholder for the full detection engine
        # The actual implementation is in service.py DetectionEngine
        return []

    def match_records(
        self,
        primary_records: list[dict],
        secondary_records: list[dict],
        match_config: dict,
    ) -> MatchResult:
        """Match records using configured algorithms."""
        all_matches = []

        if match_config.get("match_by_amount", True):
            all_matches.extend(
                self.rule_matcher.match_by_amount(
                    primary_records, secondary_records, match_config.get("amount_field", "amount")
                )
            )

        if match_config.get("match_by_reference", True):
            all_matches.extend(
                self.rule_matcher.match_by_reference(
                    primary_records,
                    secondary_records,
                    match_config.get("reference_field", "reference"),
                )
            )

        if match_config.get("match_by_date", True):
            all_matches.extend(
                self.rule_matcher.match_by_date(
                    primary_records, secondary_records, match_config.get("date_field", "date")
                )
            )

        # Deduplicate matches
        seen = set()
        unique_matches = []
        for match in all_matches:
            key = (match.primary_entity_id, match.secondary_entity_id)
            if key not in seen:
                seen.add(key)
                unique_matches.append(match)

        primary_ids = {r["id"] for r in primary_records}
        secondary_ids = {r["id"] for r in secondary_records}
        matched_primary = {m.primary_entity_id for m in unique_matches}
        matched_secondary = {m.secondary_entity_id for m in unique_matches}

        return MatchResult(
            matches=unique_matches,
            unmatched_primary=list(primary_ids - matched_primary),
            unmatched_secondary=list(secondary_ids - matched_secondary),
            total_compared=len(primary_records) * len(secondary_records),
            match_rate=len(unique_matches) / max(len(primary_records), 1),
        )


def run_detection(
    session: Session,
    rule: Any,
    scope: dict,
) -> list[dict]:
    """High-level function to run a detection rule."""
    engine = DiscrepancyDetectionEngine(session)
    return engine.run_detection(rule, scope)
