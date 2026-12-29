"""Unit tests for ml tokenizer."""

from ml.tokenizer import tokenize, token_count


def test_tokenize():
    assert tokenize("a b c") == ["a", "b", "c"]


def test_token_count():
    assert token_count("one two") == 2
