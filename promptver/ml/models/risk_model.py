"""Risk model architecture (sklearn-compatible)."""

from typing import List
import numpy as np


class RiskModel:
    """Placeholder: wrap trained classifier for risk 0-1."""

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.zeros(X.shape[0])

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return np.ones((X.shape[0], 2)) * 0.5
