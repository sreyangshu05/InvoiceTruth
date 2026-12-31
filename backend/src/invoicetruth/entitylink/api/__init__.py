"""EntityLink API routes.

P08-028 — EntityLink API, Authorization & Tenant Isolation

Implements API contracts for:
- Entity creation, retrieval, update, search
- Alias management
- Identifier management
- Candidate generation
- Match review
- Match decisions
- Entity relationships
- Merge and split workflows
- Audit history
"""

from __future__ import annotations

from .routes import router

__all__ = ["router"]
