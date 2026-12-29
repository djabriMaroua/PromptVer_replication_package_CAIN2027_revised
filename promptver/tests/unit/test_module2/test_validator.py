"""Unit tests for module2 YAML parser validator."""

import pytest

from core.models import PromptDocument
from core.exceptions import ValidationError
from modules.module2_yaml_parser.validator import validate


def test_validate_success_with_system():
    doc = PromptDocument(id="v", name="V", system="You are helpful.")
    validate(doc)


def test_validate_success_with_instruction_only():
    doc = PromptDocument(id="v", name="V", instruction="Do this.")
    validate(doc)


def test_validate_success_with_both():
    doc = PromptDocument(
        id="v", name="V", system="Role.", instruction="Directive."
    )
    validate(doc)


def test_validate_missing_id_raises():
    doc = PromptDocument(id="", name="V", system="S.")
    with pytest.raises(ValidationError, match="id"):
        validate(doc)


def test_validate_missing_name_raises():
    doc = PromptDocument(id="v", name="", system="S.")
    with pytest.raises(ValidationError, match="name"):
        validate(doc)


def test_validate_missing_role_and_directive_raises():
    doc = PromptDocument(id="v", name="V", system="", instruction=None)
    with pytest.raises(ValidationError, match="system.*instruction"):
        validate(doc)


def test_validate_output_schema_dict_valid():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        output_schema={"type": "object", "properties": {"x": {"type": "string"}}},
    )
    validate(doc)


def test_validate_output_schema_regex_valid():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        output_schema=r"^\d+$",
    )
    validate(doc)


def test_validate_output_schema_invalid_regex_raises():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        output_schema="[unclosed",
    )
    with pytest.raises(ValidationError, match="output_schema|regex"):
        validate(doc)


def test_validate_model_snapshot_valid():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        model_snapshot="gpt-4-0613",
    )
    validate(doc)


def test_validate_model_snapshot_invalid_raises():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        model_snapshot="invalid model!",  # space/special chars invalid
    )
    with pytest.raises(ValidationError, match="model_snapshot"):
        validate(doc)


def test_validate_hyperparameter_out_of_range_raises():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        hyperparameters={"temperature": 3.0},
    )
    with pytest.raises(ValidationError, match="hyperparameters|temperature"):
        validate(doc)


def test_validate_hyperparameter_valid_range():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        hyperparameters={"temperature": 0.7, "top_p": 0.9},
    )
    validate(doc)


def test_validate_output_schema_dict_no_type_properties_raises():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        output_schema={"foo": "bar"},
    )
    with pytest.raises(ValidationError, match="output_schema|type|properties|\\$schema"):
        validate(doc)


def test_validate_output_schema_empty_string_valid():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        output_schema="   ",
    )
    validate(doc)


def test_validate_hyperparameter_non_numeric_raises():
    doc = PromptDocument(
        id="v", name="V", system="S.",
        hyperparameters={"temperature": "high"},
    )
    with pytest.raises(ValidationError, match="hyperparameters|number"):
        validate(doc)


def test_validate_multiple_errors_joined():
    doc = PromptDocument(
        id="",
        name="",
        system="",
        instruction=None,
        output_schema="[unclosed",
        model_snapshot="bad!",
    )
    with pytest.raises(ValidationError) as exc_info:
        validate(doc)
    msg = str(exc_info.value)
    assert "id" in msg or "name" in msg
    assert "system" in msg or "instruction" in msg
    assert "output_schema" in msg or "regex" in msg
    assert "model_snapshot" in msg
