"""Entity match explanation & evidence provenance.

P08-017 — Entity Match Explanation & Evidence Provenance

Implements match explanations:
- Candidate entity
- Matched fields
- Conflicting fields
- Source document
- Original extracted values
- Normalized values
- Supporting evidence
- Matching rules triggered
- Score breakdown
- Processing version
- Suggested next action
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
from uuid import UUID


@dataclass(frozen=True)
class MatchExplanation:
    """Complete explanation for an entity match decision."""

    candidate_id: UUID
    candidate_role: str

    # The proposed match
    proposed_entity_id: UUID | None
    proposed_entity_name: str | None

    # Decision
    decision: str  # "auto_match" | "review" | "reject" | "create_new"
    composite_score: float
    match_category: str

    # Signal breakdown
    signal_breakdown: dict[str, dict[str, Any]] = field(default_factory=dict)

    # Matched fields with evidence
    matched_fields: list[dict[str, Any]] = field(default_factory=list)

    # Conflicting fields
    conflicting_fields: list[dict[str, Any]] = field(default_factory=list)

    # Missing fields (expected but not found)
    missing_fields: list[str] = field(default_factory=list)

    # Rules triggered
    matching_rules: list[str] = field(default_factory=list)

    # Negative evidence
    negative_evidence: list[str] = field(default_factory=list)

    # Source provenance
    source_document_id: UUID | None = None
    extraction_revision: int | None = None
    processing_version: str = "1.0.0"

    # Suggested next action
    suggested_action: str = ""
    suggested_action_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        """Serialize to dictionary for API response."""
        return {
            "candidate_id": str(self.candidate_id),
            "candidate_role": self.candidate_role,
            "proposed_entity_id": str(self.proposed_entity_id) if self.proposed_entity_id else None,
            "proposed_entity_name": self.proposed_entity_name,
            "decision": self.decision,
            "composite_score": self.composite_score,
            "match_category": self.match_category,
            "signal_breakdown": self.signal_breakdown,
            "matched_fields": self.matched_fields,
            "conflicting_fields": self.conflicting_fields,
            "missing_fields": self.missing_fields,
            "matching_rules": self.matching_rules,
            "negative_evidence": self.negative_evidence,
            "source_document_id": str(self.source_document_id) if self.source_document_id else None,
            "extraction_revision": self.extraction_revision,
            "processing_version": self.processing_version,
            "suggested_action": self.suggested_action,
            "suggested_action_reason": self.suggested_action_reason,
        }

    def to_markdown(self) -> str:
        """Format as markdown for human review."""
        lines = [
            f"# Match Explanation for Candidate {self.candidate_id}",
            f"**Role:** {self.candidate_role}",
            (
                f"**Proposed Entity:** "
                f"{self.proposed_entity_name or 'N/A'} ("
                f"{self.proposed_entity_id or 'N/A'})"
            ),
            f"**Decision:** {self.decision.upper()}",
            f"**Composite Score:** {self.composite_score:.3f}",
            f"**Match Category:** {self.match_category}",
            "",
            "## Signal Breakdown",
        ]

        for signal, details in self.signal_breakdown.items():
            lines.append(
                f"- **{signal}**: {details.get('score', 0):.3f} ({details.get('type', 'unknown')})"
            )
            if details.get("details"):
                for k, v in details["details"].items():
                    lines.append(f"  - {k}: {v}")

        if self.matched_fields:
            lines.append("\n## Matched Fields")
            for mf in self.matched_fields:
                lines.append(
                    f"- **{mf.get('field', 'unknown')}**: "
                    f"{mf.get('candidate_value', 'N/A')} ≈ "
                    f"{mf.get('entity_value', 'N/A')} (score: "
                    f"{mf.get('score', 0):.2f})"
                )

        if self.conflicting_fields:
            lines.append("\n## Conflicting Fields")
            for cf in self.conflicting_fields:
                lines.append(
                    f"- **{cf.get('field', 'unknown')}**: candidate="
                    f"{cf.get('candidate_value', 'N/A')} vs entity="
                    f"{cf.get('entity_value', 'N/A')}"
                )

        if self.missing_fields:
            lines.append(f"\n## Missing Fields: {', '.join(self.missing_fields)}")

        if self.matching_rules:
            lines.append("\n## Matching Rules Triggered")
            for rule in self.matching_rules:
                lines.append(f"- {rule}")

        if self.negative_evidence:
            lines.append("\n## Negative Evidence")
            for neg in self.negative_evidence:
                lines.append(f"- {neg}")

        lines.append(f"\n**Suggested Action:** {self.suggested_action}")
        lines.append(f"**Reason:** {self.suggested_action_reason}")

        return "\n".join(lines)


def explain_match(
    candidate_id: UUID,
    candidate_role: str,
    composite_result: Any,  # CompositeMatchResult
    exact_match: Any | None = None,
    name_match: Any | None = None,
    address_match: Any | None = None,
    contact_matches: list | None = None,
    decision: str = "review",
    composite_score: float = 0.0,
    match_category: str = "no_match",
) -> MatchExplanation:
    """Build a complete match explanation from component results."""

    explanation = MatchExplanation(
        candidate_id=candidate_id,
        candidate_role=candidate_role,
        proposed_entity_id=None,  # Would be set from composite_result
        proposed_entity_name=None,
        decision="review",
        composite_score=composite_score,
        match_category=match_category,
    )

    # Build signal breakdown
    breakdown = {}

    # Identifier signal
    if exact_match:
        explanation.matched_fields.extend(
            [
                {
                    "field": f"identifier:{m['type']}",
                    "candidate_value": m.get("raw", m["value"]),
                    "entity_value": m["value"],
                    "score": 1.0 if m.get("verified") else 0.9,
                    "evidence": "exact_identifier_match",
                    "verified": m.get("verified", False),
                }
                for m in exact_match.matched_identifiers
            ]
        )
        breakdown["identifier"] = {
            "score": 1.0 if exact_match.match_type == "exact_validated" else 0.9,
            "type": exact_match.match_type,
            "details": {
                "matched_count": len(exact_match.matched_identifiers),
                "conflicts": len(exact_match.conflicting_identifiers),
            },
        }

    # Name match
    if name_match:
        if name_match.matched_tokens:
            explanation.matched_fields.append(
                {
                    "field": "legal_name",
                    "candidate_value": name_match.candidate_name,
                    "entity_value": name_match.entity_name,
                    "score": name_match.score,
                    "evidence": "token_similarity",
                    "details": {
                        "token_jaccard": name_match.token_jaccard,
                        "jaro_winkler": name_match.jaro_winkler,
                        "legal_suffix_match": name_match.legal_suffix_match,
                    },
                }
            )
        breakdown["name"] = {
            "score": name_match.score,
            "type": name_match.match_type,
            "details": {
                "token_jaccard": name_match.token_jaccard,
                "token_overlap": name_match.token_overlap,
                "jaro_winkler": name_match.jaro_winkler,
                "legal_suffix_match": name_match.legal_suffix_match,
            },
        }

    # Address match
    if address_match:
        breakdown["address"] = {
            "score": address_match.score,
            "type": address_match.match_type,
            "details": {
                "line1_similarity": address_match.line1_similarity,
                "city_similarity": address_match.city_similarity,
                "state_match": address_match.state_match,
                "postal_match": address_match.postal_code_match,
                "country_match": address_match.country_match,
            },
        }
        if address_match.matched_components:
            explanation.matched_fields.extend(
                [
                    {"field": f"address:{comp}", "score": address_match.score}
                    for comp in address_match.matched_components
                ]
            )
        if address_match.conflicting_components:
            explanation.conflicting_fields.extend(
                [
                    {"field": f"address:{comp}", "candidate_value": "N/A", "entity_value": "N/A"}
                    for comp in address_match.conflicting_components
                ]
            )

    # Contact matches
    for cm in contact_matches or []:
        if cm.match_type != "none":
            explanation.matched_fields.append(
                {
                    "field": f"contact:{cm.contact_type}",
                    "candidate_value": cm.candidate_value,
                    "entity_value": cm.entity_value,
                    "score": cm.score,
                    "evidence": f"contact_{cm.match_type}_match",
                }
            )

    # Build matching rules list
    rules = []
    if exact_match and exact_match.match_type != "none":
        rules.append(f"exact_identifier_match:{exact_match.match_type}")
    if name_match and name_match.match_type in ("exact", "strong", "partial"):
        rules.append(f"name_similarity:{name_match.match_type}")
    if address_match and address_match.match_type in ("exact", "strong", "partial"):
        rules.append(f"address_similarity:{address_match.match_type}")
    for cm in contact_matches or []:
        if cm.match_type in ("exact", "domain"):
            rules.append(f"contact_{cm.contact_type}:{cm.match_type}")

    explanation.matching_rules = rules

    # Build signal breakdown
    if exact_match:
        explanation.signal_breakdown["identifier"] = breakdown.get("identifier", {})
    if name_match:
        explanation.signal_breakdown["name"] = breakdown.get("name", {})
    if address_match:
        explanation.signal_breakdown["address"] = breakdown.get("address", {})
    for cm in contact_matches or []:
        if cm.match_type != "none":
            explanation.signal_breakdown[f"contact_{cm.contact_type}"] = {
                "score": cm.score,
                "type": cm.match_type,
            }

    return explanation
