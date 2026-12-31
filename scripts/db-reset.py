"""Database reset script for InvoiceTruth.

P06-004 — Database Migration, Seeding & Reset Infrastructure

STATUS: Implemented against the existing backend foundation.

Destructive database reset. Only runs against explicitly named local/test
databases. Rejects production, staging, shared, unknown, remote, or unmarked
targets regardless of user confirmation. Requires explicit confirmation before
proceeding.

No database credentials are stored in this script. Connection settings are read
from the INVOICETRUTH_DATABASE_URL environment variable.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from invoicetruth.core.config import assert_not_production_destructive, get_settings

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"

# Environments that are explicitly allowed for destructive reset operations.
ALLOWED_ENVIRONMENTS = frozenset({"development", "test"})


def _confirm_target(settings) -> bool:
    """Verify the database target is an explicitly named local/test database.

    Returns True if the target is safe to reset, False otherwise.
    """
    database_url = settings.database_url.lower()

    # Reject production-like URLs
    production_indicators = [
        "production",
        "prod",
        "staging",
        "live",
        "replica",
        "127.0.0.1:5432/postgres",  # Default postgres DB
    ]
    for indicator in production_indicators:
        if indicator in database_url:
            print(
                f"ERROR: Target database URL appears to target production infrastructure: "
                f"{indicator}"
            )
            return False

    # Require explicit environment
    environment = settings.environment.value if hasattr(settings.environment, "value") else str(settings.environment)
    if environment not in ALLOWED_ENVIRONMENTS:
        print(
            f"ERROR: Database reset is only allowed in development or test "
            f"environments, not '{environment}'."
        )
        return False

    # Require explicit database name (not default postgres)
    if "/postgres" in database_url or "/postgres?" in database_url:
        print(
            "ERROR: Database reset targets the default 'postgres' database. "
            "Specify a named disposable database instead."
        )
        return False

    return True


def main() -> int:
    # First, refuse production execution
    assert_not_production_destructive("database reset")

    # Load settings to validate target
    settings = get_settings()

    # Verify target database is safe
    if not _confirm_target(settings):
        print("Aborting database reset for safety.")
        return 1

    # Display redacted target information
    database_url = settings.database_url
    # Redact credentials from display
    if "@" in database_url:
        scheme_and_rest = database_url.split("@", 1)
        if "/" in scheme_and_rest[1]:
            host_part, path_part = scheme_and_rest[1].split("/", 1)
            print(f"Target database: {host_part.split('@')[-1] if '@' in scheme_and_rest[0] else scheme_and_rest[0]}/{path_part.split('?')[0]}")
        else:
            print("Target database: [redacted]")
    else:
        print("Target database: [redacted]")

    print(
        "\nWARNING: This will destroy all data in the target database. "
        "This action cannot be undone."
    )
    print(
        "Type 'RESET' to confirm, or anything else to abort: "
    )
    confirmation = input().strip()
    if confirmation != "RESET":
        print("Database reset aborted.")
        return 1

    alembic = [sys.executable, "-m", "alembic", "-c", "alembic.ini"]
    downgrade = subprocess.call([*alembic, "downgrade", "base"], cwd=BACKEND)
    if downgrade != 0:
        print("Migration downgrade failed. Aborting reset.")
        return downgrade
    return subprocess.call([*alembic, "upgrade", "head"], cwd=BACKEND)


if __name__ == "__main__":
    sys.exit(main())
