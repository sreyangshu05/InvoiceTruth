from __future__ import annotations

import json
import sys
from pathlib import Path

from invoicetruth.api.app import create_app
from invoicetruth.core.config import reset_settings_cache

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    reset_settings_cache()
    app = create_app()
    schema = app.openapi()
    target = ROOT / "contracts" / "openapi" / "openapi.json"
    target.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
