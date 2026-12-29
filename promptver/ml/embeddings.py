"""Sentence embedding wrapper."""

from typing import List
import numpy as np


def embed(texts: List[str], model_name: str | None = None) -> np.ndarray:
    """Return embedding matrix (n, dim). Placeholder: use sentence-transformers."""
    return np.zeros((len(texts), 384))
