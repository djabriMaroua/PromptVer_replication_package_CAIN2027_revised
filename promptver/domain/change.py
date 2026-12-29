"""Change value object."""

from dataclasses import dataclass
from typing import List


@dataclass
class Change:
    operators: List[str]
    distance: float
    risk_score: float
