"""XSum generative (single-sentence news summary) P0–P3 and instrumented P0 baselines."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from typing import Any

from prompts.base import BasePrompt
from prompts.xsum_examples import XSUM_P1, XSUM_P2

# Internal placeholder matches ``BasePrompt.render``; public-facing text files use {document}.
_XSUM_DATASET = "XSum"
_XSUM_P0_ID = "xsum_P0"
_DIRECTIVE_P0 = (
    "You are tasked with summarizing a news article.\n\n"
    "Article:\n{input}\n\n"
    "Write a single-sentence summary that captures the main event or finding of the article. "
    "Output only the summary, with no preamble."
)
_P3_COT = " Briefly think through the main who/what/where before the final one-sentence summary."

_RUNTIME_APPEND_NOTE = (
    "Note: The runtime will append the actual article after this instruction block."
)


def _build(
    prompt_id: str,
    strategy: str,
    *,
    role: str | None,
    directive: str,
    constraints: list[str],
    examples: list[dict[str, str]],
    output_schema: str,
) -> BasePrompt:
    return BasePrompt(
        id=prompt_id,
        dataset=_XSUM_DATASET,
        strategy=strategy,
        role=role,
        directive=directive,
        constraints=constraints,
        examples=examples,
        output_schema=output_schema,
    )


def build_xsum_p0() -> BasePrompt:
    return _build(
        _XSUM_P0_ID,
        "P0",
        role=None,
        directive=_DIRECTIVE_P0,
        constraints=[],
        examples=[],
        output_schema="",
    )


def build_xsum_p0_typo() -> BasePrompt:
    p0 = build_xsum_p0()
    d = p0.directive.replace("summarizing", "sumarizing", 1)
    if d == p0.directive:
        d = p0.directive + " (rephrased)"  # fallback if replacement missed
    return replace(
        p0,
        id="xsum_P0_typo",
        strategy="P0_typo",
        directive=d,
    )


def build_xsum_p0_tpl() -> BasePrompt:
    p0 = build_xsum_p0()
    d = "Confirm the article text below is complete: {inpt}\n\n" + p0.directive
    return replace(
        p0,
        id="xsum_P0_tpl",
        strategy="P0_tpl",
        directive=d,
    )


def build_xsum_p0_concise() -> BasePrompt:
    p0 = build_xsum_p0()
    return replace(
        p0,
        id="xsum_P0_concise",
        strategy="P0_c",
        constraints=["Be concise."],
    )


def build_xsum_p0_role_librarian() -> BasePrompt:
    p0 = build_xsum_p0()
    return replace(
        p0,
        id="xsum_P0_role",
        strategy="P0_r",
        role="You are a domain expert librarian.",
    )


def build_xsum_p1() -> BasePrompt:
    return _build(
        "xsum_P1",
        "P1",
        role=None,
        directive=_DIRECTIVE_P0,
        constraints=[],
        examples=[dict(x) for x in XSUM_P1],
        output_schema="",
    )


def build_xsum_p2() -> BasePrompt:
    return _build(
        "xsum_P2",
        "P2",
        role=None,
        directive=_DIRECTIVE_P0,
        constraints=[],
        examples=[dict(x) for x in XSUM_P2],
        output_schema="",
    )


def build_xsum_p3() -> BasePrompt:
    d = _DIRECTIVE_P0 + _P3_COT
    return _build(
        "xsum_P3",
        "P3",
        role=None,
        directive=d,
        constraints=[],
        examples=[],
        output_schema="",
    )


def p0_xsum_file_text() -> str:
    """Exact text for ``prompts/P0_xsum.txt`` (``{document}`` placeholder, user-facing)."""
    return _DIRECTIVE_P0.replace("{input}", "{document}")


def paraphrase_instruction_for_files(paraphrase_block: str) -> str:
    """
    The instruction block for variant .txt files and index (``Article`` + output contract;
    use ``{document}`` for display, matching P0 on disk.
    """
    t = (paraphrase_block or "").strip()
    t = t.replace(_RUNTIME_APPEND_NOTE, "").strip() if _RUNTIME_APPEND_NOTE in t else t
    return t.replace("{input}", "{document}")


def p0_spec_text_for_rephrase() -> str:
    """P0 'spec' string for the Azure paraphrase user message (``{input}`` kept literal; runtime note)."""
    body = _DIRECTIVE_P0
    return f"{body}\n\n{_RUNTIME_APPEND_NOTE}"


def render_xsum_prompt(p: BasePrompt, document: str) -> str:
    """
    Full prompt for summarization: **no** trailing ``Question to classify:`` (unlike ``BasePrompt.render``).
    Supports ``{input}`` in directive; G-C2-style ``{inpt}`` is left as in ``BasePrompt.render``.

    The article body is included once via the directive (``Article:``) unless template uses other placeholders.
    """
    parts: list[str] = []
    if p.role and str(p.role).strip():
        parts.append(p.role.strip())
        parts.append("")
    directive_text = p.directive.replace("{input}", document)
    parts.append(directive_text.strip())
    if p.constraints:
        parts.append("")
        parts.append("Constraints:")
        for c in p.constraints:
            parts.append(f"- {c}")
    if p.examples:
        parts.append("")
        parts.append("Examples:")
        for ex in p.examples:
            inp = ex.get("input", "")
            out = ex.get("output", "")
            parts.append(f"Input: {inp}")
            parts.append(f"Output: {out}")
            parts.append("")
    if p.output_schema and str(p.output_schema).strip():
        parts.append(p.output_schema.strip())
    return "\n".join(parts).strip()


def render_xsum_components(components: dict[str, Any], document: str) -> str:
    """
    Render a full XSum user prompt from a catalog component dict (same shape as
    ``export_xsum_edits_jsonl`` / ``version_1_components``). Substitutes ``{input}`` in the
    directive with ``document``, matching ``render_xsum_prompt``.
    """
    parts: list[str] = []
    role = components.get("R_role")
    if role and str(role).strip():
        parts.append(str(role).strip())
        parts.append("")
    directive_text = (components.get("D_directive") or "").replace("{input}", document)
    parts.append(directive_text.strip())
    constraints = components.get("Ctx_constraints") or []
    if constraints:
        parts.append("")
        parts.append("Constraints:")
        for c in constraints:
            parts.append(f"- {str(c).strip()}")
    examples = components.get("E_examples") or []
    if examples:
        parts.append("")
        parts.append("Examples:")
        for ex in examples:
            if not isinstance(ex, dict):
                continue
            inp = ex.get("input", "")
            out = ex.get("output", "")
            parts.append(f"Input: {inp}")
            parts.append(f"Output: {out}")
            parts.append("")
    schema = (components.get("O_output_schema") or "").strip()
    if schema:
        parts.append(schema)
    return "\n".join(parts).strip()


def sha256_text(s: str) -> str:
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def sha256_base_prompt(p: BasePrompt) -> str:
    payload: dict[str, Any] = {
        "id": p.id,
        "dataset": p.dataset,
        "strategy": p.strategy,
        "role": p.role,
        "directive": p.directive,
        "constraints": list(p.constraints),
        "examples": list(p.examples),
        "output_schema": p.output_schema,
    }
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def prompt_text_public_template(p: BasePrompt) -> str:
    """Render with literal ``{document}`` and ``{inpt}`` (no sample substituted)."""
    t = render_xsum_prompt(p, "{document}")
    return t
