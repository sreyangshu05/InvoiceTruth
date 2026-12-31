"""Database seeding script for InvoiceTruth.

P06-004 — Database Migration, Seeding & Reset Infrastructure

STATUS: Implemented against the existing backend foundation.

Seeds synthetic foundation data into an explicitly named local/test database.
Uses deterministic synthetic data only - no production credentials, real
documents, or customer information.

Seeds:
- foundation.ping job (foundation job queue)
"""

from __future__ import annotations

import sys

from invoicetruth.core.config import (
    assert_not_production_destructive,
    get_settings,
    reset_settings_cache,
)
from invoicetruth.core.ids import new_correlation_id
from invoicetruth.db.session import configure_session
from invoicetruth.jobs.repository import enqueue_job


def main() -> int:
    assert_not_production_destructive("database seed")
    reset_settings_cache()
    settings = get_settings()

    # Verify target database is not production
    environment = settings.environment
    env_value = environment.value if hasattr(environment, "value") else str(environment)
    if env_value not in ("development", "test"):
        print(
            f"ERROR: Database seed is only allowed in development or test "
            f"environments, not '{environment}'."
        )
        return 1

    factory = configure_session(settings)
    session = factory()
    try:
        # Seed foundation job (idempotent)
        enqueue_job(
            session,
            job_type="foundation.ping",
            payload={"message": "seed"},
            correlation_id=new_correlation_id(),
            idempotency_key="dev-seed-foundation-ping",
        )

        session.commit()
    finally:
        session.close()

    print("Seeded idempotent foundation.ping job.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
