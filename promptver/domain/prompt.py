"""Prompt aggregate root."""

from dataclasses import dataclass
from typing import Optional


@dataclass
class Prompt:
    id: str
    name: str
    system: str
    instruction: Optional[str] = None
    context: Optional[str] = None
    examples: Optional[str] = None
