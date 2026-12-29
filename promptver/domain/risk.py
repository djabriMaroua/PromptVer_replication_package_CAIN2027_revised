"""Risk value object."""

from dataclasses import dataclass
from typing import List


@dataclass
class Risk:
    score: float
    level: str
    explanations: List[str]
