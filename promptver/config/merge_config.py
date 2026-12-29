"""Configuration for the three-way merge algorithm.

Operator–component mapping, dependency graph, and configurable thresholds
for consistency validators. No magic numbers: all thresholds have documented defaults.
"""

from dataclasses import dataclass, field
from typing import Dict, Tuple

# ---------------------------------------------------------------------------
# Operator → Component mapping (fixed)
# Each operator targets exactly one of R, D, C, E, O.
# ---------------------------------------------------------------------------
OPERATOR_COMPONENT_MAP: Dict[str, str] = {
    "E1": "D",   # Instruction Addition
    "E2": "D",   # Instruction Modification
    "E3": "D",   # Instruction Removal
    "E4": "C",   # Constraint Addition
    "E5": "C",   # Constraint Tightening
    "E6": "C",   # Constraint Removal
    "E7": "E",   # Example Addition
    "E8": "E",   # Example Modification
    "E9": "E",   # Example Removal
    "E10": "O",  # Output Format Addition
    "E11": "O",  # Output Format Modification
    "E12": "R",  # Role Addition
    "E13": "R",  # Role Modification
    "E14": "R",  # Role Removal
    "E15": "D",  # Rephrase Instruction
    "E16": "E",  # Rephrase Examples
    "E17": "D",  # Formatting Change
    "E18": "D",  # Structural Reorder
    "E19": "D",  # Generalization
    "E20": "D",  # Error Correction
}

# ---------------------------------------------------------------------------
# Component dependency graph (fixed)
# (k1, k2) -> check_id: when both components are modified (possibly on different
# branches), the validator check_id must be run on the merged prompt.
# Both (k1, k2) and (k2, k1) are considered when detecting semantic conflicts.
# ---------------------------------------------------------------------------
DEPENDENCY_GRAPH: Dict[Tuple[str, str], str] = {
    ("D", "E"): "X4",   # Directive must align with examples
    ("D", "O"): "X5",   # Directive must be compatible with output schema
    ("E", "O"): "X8",   # Example outputs must conform to schema
    ("C", "E"): "X7",   # Examples must not violate constraints
    ("C", "C"): "C1",   # Constraints must not contradict each other
    ("O", "O"): "C3",   # Schema vs inline tags (self-consistency of O; cross-merge rarely triggers)
}

# Template components used in merge candidate construction
TEMPLATE_COMPONENTS = ("R", "D", "C", "E", "O")


@dataclass
class MergeConfig:
    """Configurable parameters for merge validators. No magic numbers."""

    # X4 — D ↔ E: cosine similarity threshold. If merged_similarity < base_similarity - threshold, flag inconsistent.
    # Default 0.25; increase to be stricter (0.15 was too sensitive for added examples).
    x4_similarity_drop_threshold: float = 0.25

    # C1, X7 — NLI contradiction: flag when contradiction confidence > this value (0–1).
    # Default 0.85 per spec.
    nli_contradiction_threshold: float = 0.85

    # Sentence-transformers model for X4 (D ↔ E alignment).
    # Default per spec.
    x4_embedding_model: str = "all-mpnet-base-v2"

    # C1/X7 use the existing NLI module (modules.module3_semantic_engine.nli).
    # Set PV_NLI_MODEL env to e.g. "cross-encoder/nli-deberta-v3-base" for spec model.

    def __post_init__(self) -> None:
        if not 0 <= self.x4_similarity_drop_threshold <= 1:
            raise ValueError("x4_similarity_drop_threshold must be in [0, 1]")
        if not 0 <= self.nli_contradiction_threshold <= 1:
            raise ValueError("nli_contradiction_threshold must be in [0, 1]")


# Default config instance
DEFAULT_MERGE_CONFIG = MergeConfig()
