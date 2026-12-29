"""Base prompt P = (R, D, Ctx, E, O) and canonical render/hash."""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from typing import Any, Optional


@dataclass(frozen=True)
class BasePrompt:
    """A prompt 5-tuple P = (R, D, Ctx, E, O) for Prompt SemVer evaluation."""

    id: str
    dataset: str
    strategy: str
    role: Optional[str]
    directive: str
    constraints: list[str]
    examples: list[dict[str, str]]
    output_schema: str

    def render(self, input_text: str) -> str:
        """Render a full prompt string for the given user input text.

        Every ``{input}`` placeholder in ``directive`` is replaced with ``input_text``.
        Other placeholders (e.g. ``{inpt}`` after a partial template rename for G-C2) are left
        literal so static template checks and behavioral runs can differ.
        """
        parts: list[str] = []
        if self.role:
            parts.append(self.role.strip())
            parts.append("")
        directive_text = self.directive.replace("{input}", input_text)
        parts.append(directive_text.strip())
        if self.constraints:
            parts.append("")
            parts.append("Constraints:")
            for c in self.constraints:
                parts.append(f"- {c}")
        if self.examples:
            parts.append("")
            parts.append("Examples:")
            for ex in self.examples:
                inp = ex.get("input", "")
                out = ex.get("output", "")
                parts.append(f"Input: {inp}")
                parts.append(f"Output: {out}")
                parts.append("")
        parts.append(self.output_schema.strip())
        parts.append("")
        parts.append(f"Question to classify:\n{input_text}")
        return "\n".join(parts).strip()

    def hash(self) -> str:
        """SHA-256 of canonical JSON for stable identity across runs."""
        payload: dict[str, Any] = {
            "id": self.id,
            "dataset": self.dataset,
            "strategy": self.strategy,
            "role": self.role,
            "directive": self.directive,
            "constraints": list(self.constraints),
            "examples": list(self.examples),
            "output_schema": self.output_schema,
        }
        canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
