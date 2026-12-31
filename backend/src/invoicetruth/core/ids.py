from __future__ import annotations

import uuid


def new_id() -> uuid.UUID:
    return uuid.uuid4()


def new_correlation_id() -> str:
    return uuid.uuid4().hex
