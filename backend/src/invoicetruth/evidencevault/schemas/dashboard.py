"""EvidenceVault Dashboard schemas."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class DashboardOverviewResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    total_evidence: int
    by_status: dict[str, int]
    by_category: dict[str, int]
    by_source_module: dict[str, int]
    verification: dict[str, int]
    recent_access: dict[str, int]
    active_legal_holds: int
    active_retention_policies: int
    exports: dict[str, int]
    recent_audit_events: dict[str, int]
