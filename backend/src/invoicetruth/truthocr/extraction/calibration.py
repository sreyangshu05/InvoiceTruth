"""TruthOCR confidence calibration and tenant custom extraction schema validation."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ConfidenceCalibrator:
    """Temperature-scaling calibrator mapping raw model confidence into [0, 1]."""

    temperature: float = 1.0
    review_threshold: float = 0.80

    def calibrate(self, raw_score: float) -> float:
        clamped = min(max(raw_score, 1e-6), 1.0 - 1e-6)
        temp = max(self.temperature, 1e-3)
        logit = math.log(clamped / (1.0 - clamped))
        return round(1.0 / (1.0 + math.exp(-logit / temp)), 4)

    def needs_review(self, raw_score: float) -> bool:
        return self.calibrate(raw_score) < self.review_threshold


def validate_custom_fields(
    schema: dict[str, str],
    values: dict[str, Any],
) -> list[str]:
    """Validate per-tenant custom extraction fields against declared simple types.

    Supported type names: 'string', 'number', 'boolean'.
    """
    type_map: dict[str, tuple[type, ...]] = {
        "string": (str,),
        "number": (int, float),
        "boolean": (bool,),
    }
    errors: list[str] = []
    for field_name, value in values.items():
        if field_name not in schema:
            errors.append(f"Unknown custom field: {field_name}")
            continue
        expected_name = schema[field_name]
        expected_types = type_map.get(expected_name)
        if expected_types is None:
            errors.append(f"Unsupported type '{expected_name}' for field '{field_name}'")
            continue
        if expected_name == "number" and isinstance(value, bool):
            errors.append(f"Field '{field_name}' must be number, got bool")
        elif not isinstance(value, expected_types):
            errors.append(f"Field '{field_name}' must be {expected_name}")
    return errors
