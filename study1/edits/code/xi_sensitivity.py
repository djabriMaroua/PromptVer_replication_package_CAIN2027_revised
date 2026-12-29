"""Tier-aware ξ contributions for consistency checks (framework §3.2).

When a check appears in ``XI_CHECK_TIER_SENSITIVITY``, its contribution to the label
for tier τ is the table entry for τ (not the nominal raw ξ). Checks omitted from the
table use ``CHECK_XI_NOMINAL`` for all tiers.

``consistency_warning`` should reflect whether any checks *fired* (violation list non-empty),
independent of tier; tier only affects how much those violations pull the semver label.
"""

from __future__ import annotations

from typing import Literal

Tier = Literal["large", "mid", "small"]

# Nominal ξ when a check fires (used for checks not listed in XI_CHECK_TIER_SENSITIVITY).
CHECK_XI_NOMINAL: dict[str, int] = {
    "C1": 2,
    "C2": 0,
    "C3": 1,
    "X4": 2,
    "X5": 2,
    "X7": 2,
    "X8": 1,
    "X9": 1,
    "G1": 0,
}

XI_CHECK_TIER_SENSITIVITY: dict[str, dict[Tier, int]] = {
    "X5": {"large": 2, "mid": 2, "small": 2},
    "X8": {"large": 2, "mid": 2, "small": 2},
    "X7": {"large": 0, "mid": 1, "small": 2},
    "X9": {"large": 0, "mid": 1, "small": 2},
    "C1": {"large": 0, "mid": 1, "small": 2},
    "G1": {"large": 0, "mid": 1, "small": 2},
    "X4": {"large": 0, "mid": 1, "small": 2},
}


def xi_contribution_for_tier(check_id: str, tier: Tier) -> int:
    """Effective ξ contribution for one check at tier τ (when that check fired)."""
    if check_id in XI_CHECK_TIER_SENSITIVITY:
        return int(XI_CHECK_TIER_SENSITIVITY[check_id][tier])
    return int(CHECK_XI_NOMINAL.get(check_id, 0))


def max_xi_effective_for_tier(fired_check_ids: tuple[str, ...], tier: Tier) -> int:
    """Max tier-adjusted ξ over fired checks (empty → 0)."""
    if not fired_check_ids:
        return 0
    return max(xi_contribution_for_tier(cid, tier) for cid in fired_check_ids)
