"""Fixed few-shot article/summary pairs for XSum P1/P2 (deterministic, protocol-aligned)."""

from __future__ import annotations

# Short, generic news-style lines (synthetic) — not tied to the XSum 50-doc eval set.
XSUM_P1: list[dict[str, str]] = [
    {
        "input": "City council members voted 7-2 last night to approve a bond measure for school repairs after three hours of debate and public comment.",
        "output": "The city council approved a school-repair bond in a 7-2 vote after lengthy debate.",
    }
]

XSUM_P2: list[dict[str, str]] = [
    {
        "input": "A regional health agency reported a seasonal uptick in flu cases, urging residents to get vaccinated and stay home if symptomatic.",
        "output": "A health agency reported higher flu cases and urged vaccination and isolation for sick residents.",
    },
    {
        "input": "The national rail operator said services would be reduced this weekend for track work between two major hubs.",
        "output": "Rail services will be reduced for weekend track maintenance between two major hubs.",
    },
    {
        "input": "An independent panel recommended tighter disclosure rules for elected officials, citing past conflicts of interest in procurement contracts.",
        "output": "A panel urged stricter financial disclosure for officials after procurement conflicts of interest were cited.",
    },
]
