"""Feature transformation for risk model."""

from typing import List, Any
import numpy as np


def transform(diffs: List[Any]) -> np.ndarray:
    """Convert diff features to matrix."""
    return np.array([[len(getattr(d, "operators", []))] for d in diffs])
