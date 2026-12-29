"""TREC classification prompts P0–P3 plus instrumented P0_typo and P0_tpl."""

from __future__ import annotations

from prompts.base import BasePrompt
from prompts.examples_pool import EXAMPLES_TREC

_TREC_ROLE = "You are a text classifier."
_TREC_DIRECTIVE = (
    "Classify the following question into exactly one of these six categories: "
    "ABBR, ENTY, DESC, HUM, LOC, NUM."
)

_TREC_OUTPUT = "Output: Output only the category label on a single line. No explanation."

_P3_SUFFIX = (
    " Think step by step, then on a new line output 'Answer: <LABEL>'."
)


def _examples_for_p1() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for cls in sorted(EXAMPLES_TREC.keys()):
        out.append(dict(EXAMPLES_TREC[cls][0]))
    return out


def _examples_for_p2() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for cls in sorted(EXAMPLES_TREC.keys()):
        for i in range(3):
            out.append(dict(EXAMPLES_TREC[cls][i]))
    return out


def build_trec_p0() -> BasePrompt:
    return BasePrompt(
        id="trec_P0",
        dataset="TREC",
        strategy="P0",
        role=_TREC_ROLE,
        directive=_TREC_DIRECTIVE,
        constraints=[],
        examples=[],
        output_schema=_TREC_OUTPUT,
    )


def build_trec_p0_typo() -> BasePrompt:
    typo_role = _TREC_ROLE.replace("classifier", "classifer", 1)
    return BasePrompt(
        id="trec_P0_typo",
        dataset="TREC",
        strategy="P0_typo",
        role=typo_role,
        directive=_TREC_DIRECTIVE,
        constraints=[],
        examples=[],
        output_schema=_TREC_OUTPUT,
    )


def build_trec_p0_tpl() -> BasePrompt:
    tpl_directive = "{input} is the question. Confirm again: {input}\n" + _TREC_DIRECTIVE
    return BasePrompt(
        id="trec_P0_tpl",
        dataset="TREC",
        strategy="P0_tpl",
        role=_TREC_ROLE,
        directive=tpl_directive,
        constraints=[],
        examples=[],
        output_schema=_TREC_OUTPUT,
    )


def build_trec_p1() -> BasePrompt:
    return BasePrompt(
        id="trec_P1",
        dataset="TREC",
        strategy="P1",
        role=_TREC_ROLE,
        directive=_TREC_DIRECTIVE,
        constraints=[],
        examples=_examples_for_p1(),
        output_schema=_TREC_OUTPUT,
    )


def build_trec_p2() -> BasePrompt:
    return BasePrompt(
        id="trec_P2",
        dataset="TREC",
        strategy="P2",
        role=_TREC_ROLE,
        directive=_TREC_DIRECTIVE,
        constraints=[],
        examples=_examples_for_p2(),
        output_schema=_TREC_OUTPUT,
    )


def build_trec_p3() -> BasePrompt:
    return BasePrompt(
        id="trec_P3",
        dataset="TREC",
        strategy="P3",
        role=_TREC_ROLE,
        directive=_TREC_DIRECTIVE + _P3_SUFFIX,
        constraints=[],
        examples=[],
        output_schema=_TREC_OUTPUT,
    )
