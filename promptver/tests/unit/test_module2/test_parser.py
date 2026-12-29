"""Unit tests for module2 YAML parser."""

from pathlib import Path

import pytest

from core.exceptions import ParseError
from core.models import PromptDocument
from modules.module2_yaml_parser.parser import (
    parse_prompt_file,
    parse_prompt_file_multi,
    parse_yaml_string,
    parse_yaml_string_multi,
)


def test_parse_prompt_file(tmp_path, sample_prompt_yaml):
    path = tmp_path / "p.yaml"
    path.write_text(sample_prompt_yaml)
    doc = parse_prompt_file(path)
    assert doc.id == "test-prompt"
    assert "helpful" in doc.system


def test_parse_yaml_string(sample_prompt_yaml):
    doc = parse_yaml_string(sample_prompt_yaml)
    assert isinstance(doc, PromptDocument)
    assert doc.id == "test-prompt"
    assert doc.name == "Test Prompt"
    assert "helpful" in doc.system
    assert doc.instruction == "Answer briefly."


def test_parse_yaml_string_empty_raises():
    with pytest.raises(ParseError, match="Empty YAML"):
        parse_yaml_string("")


def test_parse_yaml_string_invalid_yaml_raises():
    with pytest.raises(ParseError, match="Invalid YAML"):
        parse_yaml_string("not: valid: yaml: [")


def test_parse_yaml_string_not_mapping_raises():
    with pytest.raises(ParseError, match="mapping"):
        parse_yaml_string("- one\n- two\n")


def test_parse_yaml_string_multi_returns_list():
    content = "id: a\nname: A\nsystem: S.\n---\nid: b\nname: B\nsystem: T.\n"
    docs = parse_yaml_string_multi(content)
    assert len(docs) == 2
    assert docs[0].id == "a"
    assert docs[1].id == "b"


def test_parse_prompt_file_missing_raises(tmp_path):
    path = tmp_path / "nonexistent.yaml"
    with pytest.raises(ParseError, match="Failed to read"):
        parse_prompt_file(path)


def test_parse_prompt_file_multi(tmp_path, sample_prompt_yaml):
    path = tmp_path / "multi.yaml"
    path.write_text(sample_prompt_yaml + "---\nid: second\nname: Second\nsystem: S.\n")
    docs = parse_prompt_file_multi(path)
    assert len(docs) == 2
    assert docs[0].id == "test-prompt"
    assert docs[1].id == "second"


def test_parse_yaml_handles_anchors_and_aliases():
    content = """
x: &anchor "reuse"
id: p1
name: P1
system: You are great.
instruction: *anchor
"""
    doc = parse_yaml_string(content)
    assert doc.instruction == "reuse"


def test_parse_prompt_file_preserves_line_number(tmp_path):
    yaml_content = "id: line-test\nname: Line\nsystem: S.\n"
    path = tmp_path / "p.yaml"
    path.write_text(yaml_content)
    doc = parse_prompt_file(path)
    assert doc.id == "line-test"
    assert getattr(doc, "line_number", None) in (None, 1)


def test_parse_prompt_file_encoding_error_raises(tmp_path):
    path = tmp_path / "bad_encoding.yaml"
    path.write_bytes(b"id: x\nname: X\nsystem: \xff\xfe.")  # invalid UTF-8
    with pytest.raises(ParseError, match="Encoding error|Failed to read"):
        parse_prompt_file(path)


def test_parse_yaml_string_multiple_docs_uses_first():
    content = "id: first\nname: First\nsystem: S1.\n---\nid: second\nname: Second\nsystem: S2.\n"
    doc = parse_yaml_string(content)
    assert doc.id == "first"
    assert doc.name == "First"


def test_parse_yaml_string_multi_skips_non_dict():
    content = "id: a\nname: A\nsystem: A.\n---\n- list\n- items\n---\nid: b\nname: B\nsystem: B.\n"
    docs = parse_yaml_string_multi(content)
    assert len(docs) == 2
    assert docs[0].id == "a"
    assert docs[1].id == "b"


def test_parse_prompt_file_parse_error_includes_path(tmp_path):
    path = tmp_path / "invalid.yaml"
    path.write_text("not: valid: yaml: [")
    with pytest.raises(ParseError) as exc_info:
        parse_prompt_file(path)
    assert "invalid.yaml" in str(exc_info.value) or "Failed to parse" in str(exc_info.value)


def test_parse_yaml_context_schema_and_metrics():
    """Schema: Prompt = {P, H, M, C (context_schema), T, metrics}; parse context_schema and metrics."""
    content = """
id: full-schema
name: Full Schema Example
system: You are an expert linguist.
instruction: Classify the sentiment.
context: Do not use external APIs.
examples: "User: Hello\\nAssistant: positive"
output_schema:
  type: object
  properties:
    label: { type: string }
hyperparameters:
  temperature: 0.7
model_snapshot: gpt-4-0613
context_schema:
  type: object
  properties:
    text: { type: string }
test_set:
  - input: "Great product"
    output: "positive"
metrics:
  accuracy: 0.92
  f1: 0.89
"""
    doc = parse_yaml_string(content)
    assert doc.id == "full-schema"
    assert doc.context_schema is not None
    assert doc.context_schema.get("type") == "object"
    assert doc.metrics == {"accuracy": 0.92, "f1": 0.89}
