"""LLM API client (OpenAI, etc.)."""

from typing import List, Dict, Any


def complete(messages: List[Dict[str, str]], model: str = "gpt-4") -> str:
    """Call LLM API; return assistant message content."""
    return ""
