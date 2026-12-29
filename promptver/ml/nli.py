"""NLI model wrapper (entailment/contradiction for semantic diff)."""

from typing import Tuple


def nli_score(premise: str, hypothesis: str) -> Tuple[float, float, float]:
    """Return (entailment, neutral, contradiction) scores."""
    return (0.0, 1.0, 0.0)
