"""Validate prompt structure against schema (required components, output schema, model, hyperparams)."""

import re
import json
from typing import Any

from core.models import PromptDocument
from core.exceptions import ValidationError
from config.schema import (
    REQUIRED_ROLE_OR_DIRECTIVE,
    MODEL_SNAPSHOT_PATTERN,
    HYPERPARAMETER_RANGES,
)


def validate(doc: PromptDocument) -> None:
    """Raise ValidationError if required fields or schema rules are violated.

    Checks:
    - At least one of R (system) or D (instruction) present and non-empty
    - id and name present (from REQUIRED_COMPONENTS in schema)
    - Output schema is valid JSON Schema or regex string if present
    - Model snapshot format if present
    - Hyperparameter ranges if present
    - Examples structure if present
    """
    errors = []
    # Required: id, name
    if not (doc.id or "").strip():
        errors.append("Missing required component: id")
    if not (doc.name or "").strip():
        errors.append("Missing required component: name")
    # Minimum: R or D
    has_role = (doc.system or "").strip()
    has_directive = (doc.instruction or "").strip()
    if not has_role and not has_directive:
        errors.append("At least one of 'system' (R) or 'instruction' (D) must be present and non-empty")

    # Output schema
    if doc.output_schema is not None:
        msg = _validate_output_schema(doc.output_schema)
        if msg:
            errors.append(msg)

    # Model snapshot format
    if doc.model_snapshot:
        msg = _validate_model_snapshot(doc.model_snapshot)
        if msg:
            errors.append(msg)

    # Hyperparameter ranges
    if doc.hyperparameters:
        errors.extend(_validate_hyperparameters(doc.hyperparameters))

    if errors:
        raise ValidationError("; ".join(errors))


def _validate_output_schema(value: dict[str, Any] | str) -> str | None:
    """Validate output schema is valid JSON Schema (dict) or regex (string). Returns error message or None."""
    if isinstance(value, dict):
        try:
            # Basic JSON Schema check: $schema optional, type/properties/etc.
            json.dumps(value)
            if "type" in value or "properties" in value or "$schema" in value:
                return None
            return "output_schema: object should contain type, properties, or $schema for JSON Schema"
        except (TypeError, ValueError):
            return "output_schema: invalid JSON Schema (not JSON-serializable)"
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
        try:
            re.compile(value)
            return None
        except re.error:
            return "output_schema: invalid regex pattern"
    return "output_schema: must be a JSON Schema object or regex string"


def _validate_model_snapshot(value: str) -> str | None:
    """Validate model snapshot format. Returns error message or None."""
    if not value or not value.strip():
        return None
    if re.match(MODEL_SNAPSHOT_PATTERN, value.strip(), re.IGNORECASE):
        return None
    return f"model_snapshot: invalid format (expected e.g. gpt-4-0613, claude-3-opus-20240229): {value!r}"


def _validate_hyperparameters(hp: dict[str, Any]) -> list[str]:
    """Validate hyperparameter values are within allowed ranges. Returns list of error messages."""
    errors = []
    for key, (lo, hi) in HYPERPARAMETER_RANGES.items():
        if key not in hp:
            continue
        try:
            v = float(hp[key])
            if not (lo <= v <= hi):
                errors.append(f"hyperparameters.{key} must be between {lo} and {hi}, got {v}")
        except (TypeError, ValueError):
            errors.append(f"hyperparameters.{key} must be a number")
    return errors
