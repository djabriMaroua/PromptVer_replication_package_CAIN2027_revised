"""Risk score HTML component."""

def risk_badge(score: float) -> str:
    """Return HTML for risk badge (low/medium/high)."""
    if score < 0.33:
        cls = "badge-low"
        level = "low"
    elif score < 0.66:
        cls = "badge-medium"
        level = "medium"
    else:
        cls = "badge-high"
        level = "high"
    return f'<span class="badge {cls}">{level}</span>'
