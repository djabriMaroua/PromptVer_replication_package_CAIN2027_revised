"""Ordinal composition rules over framework scores (patch=0, minor=1, major=2).

Rules are specified a priori; no tuning on empirical outcomes.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

__all__ = [
    "compose_max",
    "compose_xi_priority",
    "compose_majority_vote",
    "compose_xi_then_delta",
    "normalize_operator_codes",
    "has_operator_e11",
]


def normalize_operator_codes(operators: Sequence[str] | None) -> frozenset[str]:
    """Uppercase E-codes, e.g. ``e11`` → ``E11``."""
    if not operators:
        return frozenset()
    out: set[str] = set()
    for raw in operators:
        s = (raw or "").strip().upper()
        if s.startswith("E") and s[1:].isdigit():
            out.add(f"E{int(s[1:])}")
        elif s:
            out.add(s)
    return frozenset(out)


def has_operator_e11(operators: Sequence[str] | None) -> bool:
    return "E11" in normalize_operator_codes(operators)


def compose_max(eta: int, xi: int, delta: int, mu: int) -> tuple[int, str]:
    """Baseline: max(η, ξ, δ, μ) — protocol §aggregation baseline."""
    scores = (int(eta), int(xi), int(delta), int(mu))
    m = max(scores)
    return m, f"max(η={eta}, ξ={xi}, δ={delta}, μ={mu})={m}"


def compose_xi_priority(
    eta: int,
    xi: int,
    delta: int,
    mu: int,
    *,
    operators: Sequence[str] = (),
) -> tuple[int, str]:
    """Trust ξ when it fires; else E11 → major; else max(δ, μ) (η ignored)."""
    eta, xi, delta, mu = int(eta), int(xi), int(delta), int(mu)
    if xi >= 1:
        return xi, f"ξ-priority: ξ={xi}≥1 → {xi}"
    if has_operator_e11(operators):
        return 2, "ξ-priority: no ξ fire but operator E11 (format modification) → major"
    m = max(delta, mu)
    return m, f"ξ-priority: ξ=0, no E11 → max(δ={delta}, μ={mu})={m}"


def compose_majority_vote(eta: int, xi: int, delta: int, mu: int) -> tuple[int, str]:
    """Mean vote, rounded half-up; include μ only when μ≠0 (model change)."""
    eta, xi, delta, mu = int(eta), int(xi), int(delta), int(mu)
    votes = [eta, xi, delta]
    if mu != 0:
        votes.append(mu)
    if not votes:
        return 0, "majority: no votes"
    x = sum(votes) / len(votes)
    f = math.floor(x)
    # Round half-up toward higher ordinal (conservative)
    if x - f >= 0.5:
        r = min(2, f + 1)
    else:
        r = min(2, f)
    return r, f"majority: votes={votes} mean={x:.4f} → {r}"


def compose_xi_then_delta(
    eta: int,
    xi: int,
    delta: int,
    mu: int,
    *,
    operators: Sequence[str] = (),
) -> tuple[int, str]:
    """Cascade: ξ if ≥1; else δ if ≥1; else max(η|E11-only, μ)."""
    eta, xi, delta, mu = int(eta), int(xi), int(delta), int(mu)
    if xi >= 1:
        return xi, f"ξ-then-δ: ξ={xi}≥1 → {xi}"
    if delta >= 1:
        return delta, f"ξ-then-δ: ξ=0, δ={delta}≥1 → {delta}"
    eta_e11 = eta if has_operator_e11(operators) else 0
    m = max(eta_e11, mu)
    return m, f"ξ-then-δ: ξ=δ=0 → max(η_if_E11={eta_e11}, μ={mu})={m}"
