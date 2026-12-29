"""Tests for merge validators (X4, X5, X7, X8, C1)."""

import pytest

from config.merge_config import MergeConfig
from modules.module4_version_graph.merge_validators import (
    validate_x5,
    validate_x8,
    run_validator,
    _constraints_to_list,
    _examples_to_list,
)


def test_constraints_to_list():
    assert _constraints_to_list(None) == []
    assert _constraints_to_list("") == []
    assert _constraints_to_list("One rule.\nAnother rule.") == ["One rule.", "Another rule."]
    assert _constraints_to_list(["- Item 1", "Item 2"]) == ["Item 1", "Item 2"]


def test_examples_to_list():
    assert _examples_to_list(None) == []
    assert _examples_to_list([{"input": "q", "output": "a"}]) == [{"input": "q", "output": "a"}]
    s = "User: What?\nAssistant: Yes."
    assert len(_examples_to_list(s)) == 1
    assert _examples_to_list(s)[0]["output"] == "Yes."


def test_validate_x8_skip_free():
    merged = {"O": {"type": "free"}, "E": [{"input": "q", "output": "anything"}]}
    ok, _ = validate_x8(merged, None)
    assert ok is True


def test_validate_x8_string_schema():
    merged = {"O": {"type": "string"}, "E": [{"input": "q", "output": "hello"}]}
    ok, _ = validate_x8(merged, None)
    assert ok is True


def test_validate_x5_reasoning_no_free_text():
    merged = {"D": "Explain your reasoning step by step.", "O": {"type": "object", "properties": {"score": {"type": "integer"}}}}
    ok, detail = validate_x5(merged, None)
    assert ok is False
    assert "free-form" in detail or "reasoning" in detail.lower()


def test_validate_x5_reasoning_with_string_property():
    merged = {"D": "Explain why.", "O": {"type": "object", "properties": {"answer": {"type": "string"}}}}
    ok, _ = validate_x5(merged, None)
    assert ok is True


def test_validate_x5_no_reasoning_keyword():
    merged = {"D": "Return the value.", "O": {"type": "integer"}}
    ok, _ = validate_x5(merged, None)
    assert ok is True


def test_run_validator_x8():
    ok, _ = run_validator("X8", {"O": {"type": "free"}, "E": []}, config=MergeConfig())
    assert ok is True
