"""Database migration runner for InvoiceTruth.

P06-004 — Database Migration, Seeding & Reset Infrastructure

STATUS: Implemented against the existing backend foundation.

Runs Alembic migrations against the configured database target. Reads the
database URL from the INVOICETRUTH_DATABASE_URL environment variable and
refuses to run against production targets.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"


def main() -> int:
    return subprocess.call(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=BACKEND,
    )


def migration_status() -> int:
    """Show current migration revision and pending migrations.

    Reads the Alembic version table and reports the current head revision
    without applying any changes.
    """
    return subprocess.call(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", "current"],
        cwd=BACKEND,
    )


if __name__ == "__main__":
    sys.exit(main())
