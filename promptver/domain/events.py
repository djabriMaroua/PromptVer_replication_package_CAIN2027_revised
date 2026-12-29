"""Domain events."""

from dataclasses import dataclass
from typing import Any


@dataclass
class DomainEvent:
    name: str
    payload: Any


@dataclass
class PromptCommitted(DomainEvent):
    name: str = "prompt.committed"
    payload: Any = None
