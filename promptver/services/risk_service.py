"""Risk calculation service.

Orchestration: extract features from diff -> enrich with context -> risk model prediction
-> generate explanation -> cache result.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from core.models import DiffResult, RiskFeatures
from core.constants import RISK_LOW, RISK_MEDIUM, RISK_HIGH, RISK_THRESHOLDS
from modules.module3_semantic_engine.risk_model import predict_risk, predict
from modules.module3_semantic_engine.explainability import explain_risk, explain_risk_factors
from modules.module3_semantic_engine.differ import compare_components
from modules.module3_semantic_engine.operator_detector import detect_operators
from modules.module3_semantic_engine.features import build_risk_features

from services.cache_service import get_or_set, invalidate as cache_invalidate


def risk_service_compute(diffs: List[DiffResult]) -> Dict[str, Any]:
    """Compute risk from diffs (operator-based aggregate). Backward-compatible."""
    score = predict_risk(diffs)
    if score < 0.33:
        level = RISK_LOW
    elif score < 0.66:
        level = RISK_MEDIUM
    else:
        level = RISK_HIGH
    return {
        "score": score,
        "level": level,
        "explanations": explain_risk(diffs),
        "by_file": {d.prompt_id: d.risk_score for d in diffs},
    }


class RiskService:
    """Orchestrates risk calculation with optional feature extraction and caching."""

    def compute(
        self,
        diffs: List[DiffResult],
        use_cache: bool = False,
        cache_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Compute risk: aggregate from operators, add explanations.
        If use_cache and cache_key, return cached result when available.
        """
        if use_cache and cache_key:
            def _compute() -> Dict[str, Any]:
                return risk_service_compute(diffs)
            return get_or_set(cache_key, _compute)
        return risk_service_compute(diffs)

    def compute_with_features(
        self,
        repo_path: Path,
        diffs: List[DiffResult],
        old_docs: Optional[List[Any]] = None,
        new_docs: Optional[List[Any]] = None,
    ) -> Dict[str, Any]:
        """
        Extract features from diffs (when old/new docs available), enrich context,
        run full risk model prediction, generate explanation. Does not require
        old_docs/new_docs if diffs already have risk_score.
        """
        result = risk_service_compute(diffs)
        if old_docs and new_docs and len(old_docs) == len(new_docs) and len(diffs) == len(old_docs):
            from core.models import PromptDocument
            features_list: List[RiskFeatures] = []
            for i, d in enumerate(diffs):
                old_doc = old_docs[i] if i < len(old_docs) else None
                new_doc = new_docs[i] if i < len(new_docs) else None
                if not isinstance(old_doc, PromptDocument):
                    old_doc = None
                if not isinstance(new_doc, PromptDocument):
                    new_doc = None
                cc = compare_components(old_doc, new_doc)
                operators = detect_operators(cc)
                features = build_risk_features(old_doc, new_doc, cc, operators, prompt_id=d.prompt_id)
                features_list.append(features)
            if features_list:
                scores = [predict(f) for f in features_list]
                result["score"] = sum(scores) / len(scores) if scores else result["score"]
                result["by_file"] = {diffs[i].prompt_id: scores[i] for i in range(min(len(diffs), len(scores)))}
                result["explanations"] = []
                for i, (d, f) in enumerate(zip(diffs, features_list)):
                    expl = explain_risk_factors(d.risk_score, f, top_k=3)
                    result["explanations"].extend([e.description for e in expl])
        return result

    def invalidate_cache(self, key: str) -> None:
        """Invalidate cached risk result for key."""
        cache_invalidate(key)


risk_service = RiskService()
