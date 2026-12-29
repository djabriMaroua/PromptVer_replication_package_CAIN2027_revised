"""DBPedia classification prompts P0–P3 plus instrumented P0_typo and P0_tpl."""

from __future__ import annotations

from prompts.base import BasePrompt
from prompts.examples_pool import EXAMPLES_DBPEDIA

_DBP_DIRECTIVE = (
    "Classify the following text into exactly one of these 14 categories: Company, "
    "EducationalInstitution, Artist, Athlete, OfficeHolder, MeanOfTransportation, Building, "
    "NaturalPlace, Village, Animal, Plant, Album, Film, WrittenWork."
)

_DBP_OUTPUT = "Output: Output only the category label on a single line."

_P3_SUFFIX = (
    " Think step by step, then on a new line output 'Answer: <LABEL>'."
)


def _examples_for_p1() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for cls in sorted(EXAMPLES_DBPEDIA.keys()):
        out.append(dict(EXAMPLES_DBPEDIA[cls][0]))
    return out


def _examples_for_p2() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for cls in sorted(EXAMPLES_DBPEDIA.keys()):
        for i in range(3):
            out.append(dict(EXAMPLES_DBPEDIA[cls][i]))
    return out


def build_dbpedia_p0() -> BasePrompt:
    return BasePrompt(
        id="dbpedia_P0",
        dataset="DBPedia",
        strategy="P0",
        role=None,
        directive=_DBP_DIRECTIVE,
        constraints=[],
        examples=[],
        output_schema=_DBP_OUTPUT,
    )


def build_dbpedia_p0_typo() -> BasePrompt:
    typo_directive = _DBP_DIRECTIVE.replace("categories", "categores", 1)
    return BasePrompt(
        id="dbpedia_P0_typo",
        dataset="DBPedia",
        strategy="P0_typo",
        role=None,
        directive=typo_directive,
        constraints=[],
        examples=[],
        output_schema=_DBP_OUTPUT,
    )


def build_dbpedia_p0_tpl() -> BasePrompt:
    tpl_directive = "{input} is the question. Confirm again: {input}\n" + _DBP_DIRECTIVE
    return BasePrompt(
        id="dbpedia_P0_tpl",
        dataset="DBPedia",
        strategy="P0_tpl",
        role=None,
        directive=tpl_directive,
        constraints=[],
        examples=[],
        output_schema=_DBP_OUTPUT,
    )


def build_dbpedia_p1() -> BasePrompt:
    return BasePrompt(
        id="dbpedia_P1",
        dataset="DBPedia",
        strategy="P1",
        role=None,
        directive=_DBP_DIRECTIVE,
        constraints=[],
        examples=_examples_for_p1(),
        output_schema=_DBP_OUTPUT,
    )


def build_dbpedia_p2() -> BasePrompt:
    return BasePrompt(
        id="dbpedia_P2",
        dataset="DBPedia",
        strategy="P2",
        role=None,
        directive=_DBP_DIRECTIVE,
        constraints=[],
        examples=_examples_for_p2(),
        output_schema=_DBP_OUTPUT,
    )


def build_dbpedia_p3() -> BasePrompt:
    return BasePrompt(
        id="dbpedia_P3",
        dataset="DBPedia",
        strategy="P3",
        role=None,
        directive=_DBP_DIRECTIVE + _P3_SUFFIX,
        constraints=[],
        examples=[],
        output_schema=_DBP_OUTPUT,
    )
