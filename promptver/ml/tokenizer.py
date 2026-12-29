"""Text tokenization utilities."""

from typing import List


def tokenize(text: str) -> List[str]:
    """Simple word tokenize."""
    return text.split()


def token_count(text: str) -> int:
    return len(tokenize(text))
