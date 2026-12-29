"""Unit tests for module2 YAML parser normalizer."""

from core.models import PromptDocument
from modules.module2_yaml_parser.normalizer import (
    normalize_text,
    normalize_line_endings,
    normalize_unicode,
    normalize_for_comparison,
    remove_comments_for_comparison,
    sort_list_canonical,
    normalize_document_for_comparison,
)


def test_normalize_text_empty():
    assert normalize_text(None) == ""
    assert normalize_text("") == ""


def test_normalize_text_trim_and_collapse():
    assert normalize_text("  hello   world  ") == "hello world"
    assert normalize_text("a\t\tb") == "a b"


def test_normalize_text_multiline():
    assert normalize_text("  line1  \n  line2  ") == "line1\nline2"


def test_normalize_text_collapses_triple_newlines():
    assert normalize_text("a\n\n\n\nb") == "a\n\nb"


def test_normalize_line_endings():
    assert normalize_line_endings("a\r\nb\rc") == "a\nb\nc"
    assert normalize_line_endings(None) == ""


def test_normalize_unicode_nfc():
    # é can be U+00E9 or e + combining acute
    assert normalize_unicode("café") == "café"
    assert len(normalize_unicode("café")) == 4


def test_normalize_for_comparison_combines_all():
    s = "  hello  \r\n  world  "
    out = normalize_for_comparison(s)
    assert "hello" in out and "world" in out
    assert "\r" not in out
    assert out.strip() == out


def test_remove_comments_for_comparison():
    s = "id: x # comment"
    out = remove_comments_for_comparison(s)
    assert out.startswith("id: x")
    assert "# comment" not in out


def test_remove_comments_preserves_quoted_hash():
    s = 'msg: "use #hashtag"'
    assert "#hashtag" in remove_comments_for_comparison(s)


def test_remove_comments_preserves_single_quoted_hash():
    s = "msg: 'use #hashtag'"
    assert "#hashtag" in remove_comments_for_comparison(s)


def test_sort_list_canonical():
    assert sort_list_canonical([3, 1, 2]) == [1, 2, 3]
    assert sort_list_canonical([{"b": 1, "a": 2}]) == [{"a": 2, "b": 1}]


def test_sort_list_canonical_unsortable_returns_unchanged():
    """When comparison raises TypeError, return list unchanged."""
    unorderable = [object(), object()]
    result = sort_list_canonical(unorderable)
    assert result is unorderable or result == unorderable


def test_normalize_document_for_comparison():
    doc = PromptDocument(
        id="n",
        name="N",
        system="  You are X.  \r\n  Be concise.  ",
        instruction=" Do it. ",
    )
    out = normalize_document_for_comparison(doc)
    assert "You are X." in out.system and "Be concise." in out.system
    assert "\r" not in out.system
    assert out.instruction == "Do it."
    assert out.id == doc.id


def test_normalize_document_for_comparison_with_none_fields():
    doc = PromptDocument(
        id="n",
        name="N",
        system="  S.  ",
        instruction=None,
        context=None,
        examples=None,
    )
    out = normalize_document_for_comparison(doc)
    assert out.instruction is None
    assert out.context is None
    assert out.examples is None
    assert out.system.strip() == "S."
