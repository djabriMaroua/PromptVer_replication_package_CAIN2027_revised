"""Unit tests for module2 YAML parser serializer."""

from core.models import PromptDocument
from modules.module2_yaml_parser.parser import parse_yaml_string
from modules.module2_yaml_parser.serializer import to_yaml, to_yaml_block, to_yaml_flow


def test_to_yaml_basic():
    doc = PromptDocument(id="s", name="S", system="You are S.")
    out = to_yaml(doc)
    assert "id:" in out
    assert "s" in out
    assert "system:" in out
    assert "You are S." in out


def test_to_yaml_excludes_none_and_line_number():
    doc = PromptDocument(
        id="e", name="E", system="S.",
        instruction=None,
        line_number=5,
    )
    out = to_yaml(doc)
    assert "instruction" not in out or "null" not in out
    assert "line_number" not in out


def test_to_yaml_block():
    doc = PromptDocument(id="b", name="B", system="Multi\nline.")
    out = to_yaml_block(doc)
    assert "id:" in out
    assert "Multi" in out


def test_to_yaml_flow():
    doc = PromptDocument(id="f", name="F", system="Short.")
    out = to_yaml_flow(doc)
    assert "id:" in out
    assert "Short." in out


def test_round_trip_parse_serialize_parse():
    doc = PromptDocument(
        id="r", name="Round", system="You are helpful.",
        instruction="Answer.",
        context="No code.",
    )
    yaml_str = to_yaml(doc)
    doc2 = parse_yaml_string(yaml_str)
    assert doc2.id == doc.id
    assert doc2.name == doc.name
    assert doc2.system == doc.system
    assert doc2.instruction == doc.instruction
    assert doc2.context == doc.context


def test_to_yaml_allow_unicode_false():
    doc = PromptDocument(id="u", name="U", system="Café")
    out = to_yaml(doc, allow_unicode=False)
    assert "id:" in out
    # Round-trip with allow_unicode=False still parses correctly
    doc2 = parse_yaml_string(out)
    assert doc2.id == doc.id and doc2.name == doc.name and doc2.system == doc.system
