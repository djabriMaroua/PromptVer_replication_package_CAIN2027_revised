"""Unit tests for module2 YAML parser canonicalizer."""

from core.models import PromptDocument
from modules.module2_yaml_parser.canonicalizer import (
    canonical_hash,
    canonical_hash_cached,
    clear_canonical_cache,
)


def test_canonical_hash_stable():
    doc = PromptDocument(id="h", name="H", system="You are helpful.")
    h1 = canonical_hash(doc)
    h2 = canonical_hash(doc)
    assert h1 == h2
    assert len(h1) == 16


def test_canonical_hash_same_content_same_hash():
    doc1 = PromptDocument(id="a", name="A", system="Hello.")
    doc2 = PromptDocument(id="a", name="A", system="Hello.")
    assert canonical_hash(doc1) == canonical_hash(doc2)


def test_canonical_hash_different_content_different_hash():
    doc1 = PromptDocument(id="a", name="A", system="Hello.")
    doc2 = PromptDocument(id="a", name="A", system="World.")
    assert canonical_hash(doc1) != canonical_hash(doc2)


def test_canonical_hash_length_parameter():
    doc = PromptDocument(id="x", name="X", system="S.")
    h8 = canonical_hash(doc, length=8)
    h_full = canonical_hash(doc, length=None)
    assert len(h8) == 8
    assert len(h_full) == 64  # sha256 hex


def test_canonical_hash_algorithm():
    doc = PromptDocument(id="x", name="X", system="S.")
    h_sha = canonical_hash(doc, algorithm="sha256", length=16)
    h_md5 = canonical_hash(doc, algorithm="md5", length=16)
    assert len(h_sha) == 16
    assert len(h_md5) == 16
    assert h_sha != h_md5


def test_canonical_hash_cached_returns_same():
    doc = PromptDocument(id="c", name="C", system="Cached.")
    h1 = canonical_hash_cached(doc)
    h2 = canonical_hash_cached(doc)
    assert h1 == h2


def test_clear_canonical_cache():
    clear_canonical_cache()
    doc = PromptDocument(id="x", name="X", system="S.")
    canonical_hash_cached(doc)
    clear_canonical_cache()
    # Should not raise; second call returns fresh hash
    h = canonical_hash_cached(doc)
    assert len(h) == 16


def test_canonical_hash_nested_structure_stable():
    """Hash is stable for docs with nested dict/list (output_schema, test_set)."""
    doc = PromptDocument(
        id="n",
        name="N",
        system="S.",
        output_schema={"type": "object", "properties": {"a": {"type": "string"}}},
        test_set=[{"input": "x", "output": "y"}],
    )
    h1 = canonical_hash(doc)
    h2 = canonical_hash(doc)
    assert h1 == h2
    assert len(h1) == 16
