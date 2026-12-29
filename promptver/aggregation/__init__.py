"""Label composition rules (post-hoc aggregation over η, ξ, δ, μ scores)."""

from aggregation.compositions import (
    compose_majority_vote,
    compose_max,
    compose_xi_priority,
    compose_xi_then_delta,
)

__all__ = [
    "compose_max",
    "compose_xi_priority",
    "compose_majority_vote",
    "compose_xi_then_delta",
]
