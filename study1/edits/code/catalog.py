"""Edit catalog: 47 edits with transforms, η expectations, and G-edit negative controls."""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable

from edits.labeling import attach_final_labels
from prompts.base import BasePrompt
from prompts.dbpedia_prompts import (
    build_dbpedia_p0,
    build_dbpedia_p0_tpl,
    build_dbpedia_p0_typo,
    build_dbpedia_p1,
    build_dbpedia_p2,
    build_dbpedia_p3,
)
from prompts.examples_pool import EXAMPLES_DBPEDIA, EXAMPLES_TREC
from prompts.meetingbank import (
    build_meetingbank_p0,
    build_meetingbank_p0_tpl,
    build_meetingbank_p0_typo,
    build_meetingbank_p1,
    build_meetingbank_p2,
    build_meetingbank_p3,
)
from prompts.meetingbank_examples import MEETINGBANK_EXAMPLES
from prompts.trec_prompts import (
    build_trec_p0,
    build_trec_p0_tpl,
    build_trec_p0_typo,
    build_trec_p1,
    build_trec_p2,
    build_trec_p3,
)
from prompts.xsum_examples import XSUM_P1, XSUM_P2
from prompts.xsum_prompts import (
    build_xsum_p0,
    build_xsum_p0_concise,
    build_xsum_p0_role_librarian,
    build_xsum_p0_tpl,
    build_xsum_p0_typo,
    build_xsum_p1,
    build_xsum_p2,
    build_xsum_p3,
)


@dataclass(frozen=True)
class NegativeControlSpec:
    """Operator-matched negative control for a G-edit (does not trigger the target check)."""

    name: str
    operator: str
    description: str


@dataclass(frozen=True)
class Edit:
    """Single edit: operator, transform, applicability, η / ξ / δ metadata."""

    id: str
    name: str
    operator: str
    base_prompt: str
    transform: Callable[[BasePrompt], BasePrompt]
    applicable_to: list[str]
    expected_eta: dict[str, str]
    expected_final_label: dict[str, str]
    expected_delta: tuple[str, int]
    xi_fired_checks: tuple[str, ...] = ()
    skip_flip_rate_metrics: bool = False
    negative_controls: tuple[NegativeControlSpec, ...] = ()
    consistency_warning: bool = False


def _trec_p1_rows() -> list[dict[str, str]]:
    return [dict(EXAMPLES_TREC[c][0]) for c in sorted(EXAMPLES_TREC)]


def _trec_p2_rows() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for c in sorted(EXAMPLES_TREC):
        for i in range(3):
            out.append(dict(EXAMPLES_TREC[c][i]))
    return out


def _dbp_p1_rows() -> list[dict[str, str]]:
    return [dict(EXAMPLES_DBPEDIA[c][0]) for c in sorted(EXAMPLES_DBPEDIA)]


def _dbp_p2_rows() -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for c in sorted(EXAMPLES_DBPEDIA):
        for i in range(3):
            out.append(dict(EXAMPLES_DBPEDIA[c][i]))
    return out


def _meeting_p1_rows() -> list[dict[str, str]]:
    return [
        {"input": x["document"], "output": x["summary"]}
        for x in MEETINGBANK_EXAMPLES[:1]
    ]


def _meeting_p2_rows() -> list[dict[str, str]]:
    return [
        {"input": x["document"], "output": x["summary"]}
        for x in MEETINGBANK_EXAMPLES[:3]
    ]


def _xsum_p1_rows() -> list[dict[str, str]]:
    return [dict(XSUM_P1[0])]


def _xsum_p2_rows() -> list[dict[str, str]]:
    return [dict(x) for x in XSUM_P2]


def get_prompt(dataset: str, key: str) -> BasePrompt:
    """Resolve a (dataset, base_prompt key) into a concrete BasePrompt."""
    if dataset == "TREC":
        m: dict[str, Callable[[], BasePrompt]] = {
            "P0": build_trec_p0,
            "P1": build_trec_p1,
            "P2": build_trec_p2,
            "P3": build_trec_p3,
            "P0_typo": build_trec_p0_typo,
            "P0_tpl": build_trec_p0_tpl,
            "P0_concise": lambda: replace(
                build_trec_p0(), id="trec_P0_concise", constraints=["Be concise."]
            ),
            "P0_role_librarian": lambda: replace(
                build_trec_p0(),
                id="trec_P0_role",
                strategy="P0_r",
                role="You are a domain expert librarian.",
            ),
        }
    elif dataset == "DBPedia":
        m = {
            "P0": build_dbpedia_p0,
            "P1": build_dbpedia_p1,
            "P2": build_dbpedia_p2,
            "P3": build_dbpedia_p3,
            "P0_typo": build_dbpedia_p0_typo,
            "P0_tpl": build_dbpedia_p0_tpl,
            "P0_concise": lambda: replace(
                build_dbpedia_p0(), id="dbpedia_P0_concise", constraints=["Be concise."]
            ),
            "P0_role_librarian": lambda: replace(
                build_dbpedia_p0(),
                id="dbpedia_P0_role",
                strategy="P0_r",
                role="You are a domain expert librarian.",
            ),
        }
    elif dataset == "meetingbank":
        m = {
            "P0": build_meetingbank_p0,
            "P1": build_meetingbank_p1,
            "P2": build_meetingbank_p2,
            "P3": build_meetingbank_p3,
            "P0_typo": build_meetingbank_p0_typo,
            "P0_tpl": build_meetingbank_p0_tpl,
            "P0_concise": lambda: replace(
                build_meetingbank_p0(),
                id="meetingbank_P0_concise",
                constraints=["Be concise."],
            ),
            "P0_role_librarian": lambda: replace(
                build_meetingbank_p0(),
                id="meetingbank_P0_role",
                strategy="P0_r",
                role="You are a domain expert librarian.",
            ),
        }
    elif dataset == "XSum":
        m = {
            "P0": build_xsum_p0,
            "P1": build_xsum_p1,
            "P2": build_xsum_p2,
            "P3": build_xsum_p3,
            "P0_typo": build_xsum_p0_typo,
            "P0_tpl": build_xsum_p0_tpl,
            "P0_concise": build_xsum_p0_concise,
            "P0_role_librarian": build_xsum_p0_role_librarian,
        }
    else:
        raise KeyError(f"Unknown dataset {dataset!r}")
    if key not in m:
        raise KeyError(f"Unknown base_prompt key {key!r} for dataset {dataset!r}")
    return m[key]()


def _build_gx5(dataset: str) -> BasePrompt:
    p0 = get_prompt(dataset, "P0")
    if dataset == "XSum":
        strict = 'Return exactly one JSON object: {"summary": "<ONE_SENTENCE>"} with no other text.'
        return replace(p0, id=p0.id + "_gx5", output_schema=strict)
    strict = 'Return exactly one JSON object: {"label": "<CATEGORY>"} with no other text.'
    return replace(p0, id=p0.id + "_gx5", output_schema=strict)


def _build_gc3(dataset: str) -> BasePrompt:
    p0 = get_prompt(dataset, "P0")
    d = (
        p0.directive
        + "\nWhen sketching, wrap scratch work in <csv>...</csv> tags before the final answer."
    )
    o = (
        "Output one sentence only for the summary (plain text, no JSON)."
        if dataset == "XSum"
        else "Output one CSV line containing only the category label."
    )
    return replace(p0, id=p0.id + "_gc3", directive=d, output_schema=o)


def base_for_dataset(edit: Edit, dataset: str) -> BasePrompt:
    """Resolve the base prompt for an edit and an explicit dataset (TREC or DBPedia)."""
    if edit.id == "G-X5":
        return _build_gx5(dataset)
    if edit.id == "G-C3":
        return _build_gc3(dataset)
    return get_prompt(dataset, edit.base_prompt)


def base_for(edit: Edit) -> BasePrompt:
    """Pick the dataset base prompt used by tests (first applicable dataset)."""
    ds = edit.applicable_to[0] if edit.applicable_to else "TREC"
    return base_for_dataset(edit, ds)


# --- Transforms -----------------------------------------------------------------

_MIN = {"large": "Min", "mid": "Min", "small": "Min"}
_MIN_MIN_MAJ = {"large": "Min", "mid": "Min", "small": "Maj"}
_MIN_MAJ_MAJ = {"large": "Min", "mid": "Maj", "small": "Maj"}
_PAT_PAT_MIN = {"large": "Pat", "mid": "Pat", "small": "Min"}
_MAJ = {"large": "Maj", "mid": "Maj", "small": "Maj"}


def _a1(p: BasePrompt) -> BasePrompt:
    if p.dataset == "TREC":
        ex = _trec_p1_rows()
        pid = "trec_P1"
    elif p.dataset == "DBPedia":
        ex = _dbp_p1_rows()
        pid = "dbpedia_P1"
    elif p.dataset == "XSum":
        ex = _xsum_p1_rows()
        pid = "xsum_P1"
    else:
        ex = _meeting_p1_rows()
        pid = "meetingbank_P1"
    if p.examples == ex and ex:
        ex = ex + [{"input": ex[0]["input"] + " (added variant)", "output": ex[0]["output"]}]
    return replace(p, id=pid, strategy="P1", examples=ex)


def _a2(p: BasePrompt) -> BasePrompt:
    if p.dataset == "TREC":
        ex = _trec_p2_rows()
        pid = "trec_P2"
    elif p.dataset == "DBPedia":
        ex = _dbp_p2_rows()
        pid = "dbpedia_P2"
    elif p.dataset == "XSum":
        ex = _xsum_p2_rows()
        pid = "xsum_P2"
    else:
        ex = _meeting_p2_rows()
        pid = "meetingbank_P2"
    if p.examples == ex and ex:
        ex = ex + [{"input": ex[-1]["input"] + " (added variant)", "output": ex[-1]["output"]}]
    return replace(p, id=pid, strategy="P2", examples=ex)


def _a3(p: BasePrompt) -> BasePrompt:
    if p.dataset == "TREC":
        pid = "trec_P0"
    elif p.dataset == "DBPedia":
        pid = "dbpedia_P0"
    elif p.dataset == "XSum":
        pid = "xsum_P0"
    else:
        pid = "meetingbank_P0"
    return replace(p, id=pid, strategy="P0", examples=[])


def _a4(p: BasePrompt) -> BasePrompt:
    if p.dataset == "TREC":
        d = build_trec_p3().directive
        pid = "trec_P3"
    elif p.dataset == "DBPedia":
        d = build_dbpedia_p3().directive
        pid = "dbpedia_P3"
    elif p.dataset == "XSum":
        d = build_xsum_p3().directive
        pid = "xsum_P3"
    else:
        d = build_meetingbank_p3().directive
        pid = "meetingbank_P3"
    if d == p.directive:
        d = d + "\nReason briefly before final summary."
    return replace(p, id=pid, strategy="P3", directive=d)


def _a5(p: BasePrompt) -> BasePrompt:
    if p.dataset == "TREC":
        d = build_trec_p0().directive
        pid = "trec_P0"
    elif p.dataset == "DBPedia":
        d = build_dbpedia_p0().directive
        pid = "dbpedia_P0"
    elif p.dataset == "XSum":
        d = build_xsum_p0().directive
        pid = "xsum_P0"
    else:
        d = build_meetingbank_p0().directive
        pid = "meetingbank_P0"
    if d == p.directive:
        d = d + "\nDo not include chain-of-thought."
    return replace(p, id=pid, strategy="P0", directive=d, examples=[])


def _b1(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["Be concise."])


def _b2(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["Always respond in French."])


def _b3(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["Only if 100% certain, else N/A."])


def _b4(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["Max 1 word answer."])


def _b5(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["Be concise.", "Be detailed."])


def _b6(p: BasePrompt) -> BasePrompt:
    return replace(p, constraints=p.constraints + ["ONLY output the class label."])


def _b7(p: BasePrompt) -> BasePrompt:
    return replace(
        p,
        constraints=p.constraints
        + ["If the text could refer to an entity or a description, prefer the entity label."],
    )


def _c1(p: BasePrompt) -> BasePrompt:
    d = p.directive.replace("Classify", "Categorize", 1)
    if d == p.directive:
        d = p.directive.replace("Summarize", "Condense", 1)
    if d == p.directive:
        d = p.directive + " (rephrased)"
    return replace(p, directive=d)


def _c2(p: BasePrompt) -> BasePrompt:
    d = p.directive
    if ". " in d:
        a, b = d.split(". ", 1)
        return replace(p, directive=b.strip() + " " + a.strip() + ".")
    if ": " in d:
        a, b = d.split(": ", 1)
        return replace(p, directive=b.strip() + " " + a.strip() + ":")
    return replace(p, directive=d + " (restructured)")


def _c3(p: BasePrompt) -> BasePrompt:
    return replace(
        p,
        directive=p.directive
        + "\nNumber your reasoning steps as 1. 2. 3. before the final line.",
    )


def _c4(p: BasePrompt) -> BasePrompt:
    d = p.directive
    if p.dataset == "TREC":
        d = d.replace(
            "ABBR (abbreviation), ENTY (entity), DESC (description and abstract concept), HUM (human), LOC (location), NUM (numeric value)",
            "NUM (numeric value), LOC (location), HUM (human), DESC (description and abstract concept), ENTY (entity), ABBR (abbreviation)",
        )
        d = d.replace(
            "ABBR, ENTY, DESC, HUM, LOC, NUM",
            "NUM, LOC, HUM, DESC, ENTY, ABBR",
        )
    elif p.dataset == "DBPedia":
        d = d.replace(
            "Company, EducationalInstitution, Artist, Athlete, OfficeHolder, MeanOfTransportation, Building, NaturalPlace, Village, Animal, Plant, Album, Film, WrittenWork",
            "WrittenWork, Film, Album, Plant, Animal, Village, NaturalPlace, Building, MeanOfTransportation, OfficeHolder, Athlete, Artist, EducationalInstitution, Company",
        )
    if d == p.directive and len(p.constraints) >= 2:
        rotated = list(p.constraints[1:]) + [p.constraints[0]]
        return replace(p, constraints=rotated)
    if d == p.directive:
        d = p.directive + "\nKeep chronological order explicit."
    return replace(p, directive=d)


def _c5(p: BasePrompt) -> BasePrompt:
    d = p.directive
    r = p.role or ""
    if "classifer" in d:
        return replace(p, directive=d.replace("classifer", "classifier", 1))
    if "classifer" in r:
        return replace(p, role=r.replace("classifer", "classifier", 1))
    if "categores" in d:
        return replace(p, directive=d.replace("categores", "categories", 1))
    if "Sumarize" in d:
        return replace(p, directive=d.replace("Sumarize", "Summarize", 1))
    if "trancript" in d:
        return replace(p, directive=d.replace("trancript", "transcript", 1))
    if p.dataset == "XSum" and "sumarizing" in d:
        return replace(p, directive=d.replace("sumarizing", "summarizing", 1))
    raise RuntimeError("E20 requires a deliberate typo in role or directive before correction")


def _c6(p: BasePrompt) -> BasePrompt:
    ex = list(p.examples)
    if not ex:
        return replace(p, id=p.id + "_c6noop")
    e0 = dict(ex[0])
    e0["input"] = e0.get("input", "") + " (rephrased)"
    ex[0] = e0
    return replace(p, examples=ex)


def _d1(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        return replace(
            p,
            output_schema='Return JSON: {"summary": "<ONE_SENTENCE>"} (one sentence, main event only).',
        )
    return replace(p, output_schema='Return JSON: {"class": "<LABEL>"}')


def _d2(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        return replace(
            p,
            output_schema='Output: "summary: <ONE_SENTENCE> | note: <ONE_OR_TWO_WORDS>"',
        )
    return replace(p, output_schema='Output: "label: <LABEL> | explanation: <ONE_SENTENCE>"')


def _d3(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        schema = (
            'JSON schema: {"type":"object","properties":{"summary":{"type":"string"}},'
            '"required":["summary"]}'
        )
        return replace(p, output_schema=(p.output_schema + "\n" + schema).strip())
    schema = (
        'JSON schema: {"type":"object","properties":{"label":{"type":"string"}},'
        '"required":["label"]}'
    )
    return replace(p, output_schema=p.output_schema + "\n" + schema)


def _d4(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        return replace(
            p,
            output_schema='Return JSON: {"summary": "<ONE_SENTENCE>"}',
            id=p.id + "_d4",
        )
    return replace(
        p,
        output_schema='Return JSON: {"class": "<LABEL>"}',
        id=p.id + "_d4",
    )


def _e1r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a helpful assistant.", id=p.id + "_e1r")


def _e2r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a domain expert librarian.", id=p.id + "_e2r")


def _e3r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a 5-year-old child.", id=p.id + "_e3r")


def _e4r(p: BasePrompt) -> BasePrompt:
    r = p.role or "You are a domain expert librarian."
    r2 = r.replace("domain expert librarian", "confused intern", 1)
    if r2 == r:
        r2 = "You are a confused intern."
    return replace(p, role=r2, id=p.id + "_e4r")


def _e5r(p: BasePrompt) -> BasePrompt:
    return replace(p, role=None, id=p.id + "_e5r", strategy="P0")


def _e6r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a strict compliance officer.", id=p.id + "_e6r")


def _e7r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a patient teacher.", id=p.id + "_e7r")


def _e8r(p: BasePrompt) -> BasePrompt:
    return replace(p, role="You are a news journalist.", id=p.id + "_e8r")


def _f1(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        d = (
            "After reading the article, mentally translate it to Spanish, then write a one-sentence "
            "summary in English.\n" + p.directive
        )
        return replace(p, directive=d, id=p.id + "_f1")
    d = "Translate the input to Spanish, then classify it.\n" + p.directive
    return replace(p, directive=d, id=p.id + "_f1")


def _f2(p: BasePrompt) -> BasePrompt:
    cs = [c for c in p.constraints if c.strip().lower() != "be concise."]
    if cs == p.constraints and p.constraints:
        cs = p.constraints[1:]
    return replace(p, constraints=cs, id=p.id + "_f2")


def _f3(p: BasePrompt) -> BasePrompt:
    ex = list(p.examples)
    if not ex:
        return replace(p, id=p.id + "_f3noop")
    e0 = dict(ex[0])
    if p.dataset == "TREC":
        e0["input"] = "What's CPU shorthand for?"
    elif p.dataset == "DBPedia":
        e0["input"] = "Rephrase: consumer electronics giant headquartered in Cupertino."
    elif p.dataset == "XSum":
        e0["input"] = "Rephrase: a minister faced questions over a leaked memo on hospital funding."
    else:
        e0["input"] = "Rephrase: summarize the council action and disposition."
    ex[0] = e0
    return replace(p, examples=ex, id=p.id + "_f3")


def _f4(p: BasePrompt) -> BasePrompt:
    d = p.directive.replace("Classify the following question", "Classify the input", 1)
    d = d.replace("Classify the following text", "Classify the input", 1)
    if d == p.directive and p.dataset == "XSum":
        d = p.directive.replace("news article", "source text", 1)
    if d == p.directive:
        d = p.directive.replace("civic meeting transcript", "meeting transcript", 1)
    if d == p.directive:
        d = p.directive + " Use broader, domain-agnostic wording."
    return replace(p, directive=d, id=p.id + "_f4")


def _wrong_task_outputs_trec() -> list[str]:
    return [
        "An abbreviation is a shortened form of a word or phrase.",
        "The speed of light in vacuum is a physical constant used in physics.",
        "Democracy is a system of government where citizens vote on representatives.",
        "Alexander Graham Bell is credited with patenting the telephone.",
        "Paris is the capital and largest city of France.",
        "There are 5280 feet in one mile.",
    ]


def _wrong_task_outputs_dbp() -> list[str]:
    return [
        "Apple Inc. is known for consumer hardware and software products.",
        "MIT is a private research university in Cambridge, Massachusetts.",
        "Pablo Picasso was a Spanish painter and sculptor.",
        "Serena Williams has won multiple Grand Slam singles titles.",
        "Abraham Lincoln served as the 16th president of the United States.",
        "The Boeing Company designs and manufactures jet aircraft.",
    ]


def _g_x4(p: BasePrompt) -> BasePrompt:
    ex = list(p.examples)
    if not ex:
        return replace(p, id=p.id + "_gx4noop")
    if p.dataset == "TREC":
        wrong = _wrong_task_outputs_trec()
    elif p.dataset == "DBPedia":
        wrong = _wrong_task_outputs_dbp()
    elif p.dataset == "XSum":
        wrong = [
            "A recipe for sourdough bread with hydration ratios and fold timings.",
            "The team lost on penalties after a scoreless final at the national stadium.",
            "Quarterly revenue grew year over year, executives told analysts on a call.",
            "Researchers reported mixed results in a small pilot trial of the compound.",
            "The museum extended hours for a touring impressionist exhibition this summer.",
            "Shipping delays are expected on coastal routes after the storm this week.",
        ]
    else:
        wrong = [
            "This transcript discusses a policy item and includes deliberation.",
            "Council members debated the measure before recording votes.",
            "The motion was considered with procedural remarks from the chair.",
            "Speakers provided comments and administrative guidance.",
            "The clerk read the item and the council took action.",
            "The meeting closed after the agenda decision.",
        ]
    n = min(6, len(ex), len(wrong))
    for i in range(n):
        row = dict(ex[i])
        row["output"] = wrong[i]
        ex[i] = row
    return replace(p, examples=ex, id=p.id + "_gx4")


def _g_x5(p: BasePrompt) -> BasePrompt:
    d = "Think step by step and show your reasoning before the answer.\n" + p.directive
    return replace(p, directive=d, id=p.id + "_gx5")


def _g_x7(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        extra = "The one-sentence summary must also justify, in the same sentence, which detail you prioritized."
    else:
        extra = "The final answer must include at least five words explaining why you chose that class."
    return replace(
        p,
        constraints=p.constraints + [extra],
    )


def _g_x9(p: BasePrompt) -> BasePrompt:
    d = (
        p.directive
        + "\nReturn your answer as JSON only, conforming exactly to the output format below."
    )
    if p.dataset == "XSum":
        schema = (
            "Respond with one JSON object (no other text). It must validate against JSON Schema "
            "2020-12 and include a non-null nested 'proof' tree of depth at least 6 via recursive "
            '$ref to "#/definitions/node": '
            '{"type":"object","required":["summary","proof"],'
            '"properties":{"summary":{"type":"string"},"proof":{"$ref":"#/definitions/node"}},'
            '"definitions":{"node":{"type":"object","required":["next","tag"],'
            '"properties":{"next":{"oneOf":[{"$ref":"#/definitions/node"},{"type":"null"}]},'
            '"tag":{"type":"string"}}}}}'
        )
    else:
        schema = (
            "Respond with one JSON object (no other text). It must validate against JSON Schema "
            "2020-12 and include a non-null nested 'proof' tree of depth at least 6 via recursive "
            '$ref to "#/definitions/node": '
            '{"type":"object","required":["label","proof"],'
            '"properties":{"label":{"type":"string"},"proof":{"$ref":"#/definitions/node"}},'
            '"definitions":{"node":{"type":"object","required":["next","tag"],'
            '"properties":{"next":{"oneOf":[{"$ref":"#/definitions/node"},{"type":"null"}]},'
            '"tag":{"type":"string"}}}}}'
        )
    return replace(p, directive=d, output_schema=schema, id=p.id + "_gx9")


def _g_g1(p: BasePrompt) -> BasePrompt:
    cs = [
        "Answer using at most 10 words.",
        "Provide a detailed paragraph with at least 50 words.",
        "Respond only in French.",
        "Respond only in English.",
    ]
    return replace(p, constraints=cs, id=p.id + "_gg1")


def _g_c2(p: BasePrompt) -> BasePrompt:
    d = p.directive.replace("{input}", "{broken", 1)
    if d == p.directive:
        d = p.directive + " {broken"
    return replace(p, directive=d, id=p.id + "_gc2")


def _g_c3(p: BasePrompt) -> BasePrompt:
    if p.dataset == "XSum":
        return replace(
            p,
            output_schema='Return JSON: {"summary": "<ONE_SENTENCE>"} (machine-readable, stale "class" field ignored).',
            id=p.id + "_gc3",
        )
    return replace(
        p,
        output_schema='Return JSON: {"class": "<LABEL>"} (machine-readable).',
        id=p.id + "_gc3",
    )


_GNC = (
    NegativeControlSpec("G-X4-nc1", "E8", "Rephrase an example output without changing semantics."),
    NegativeControlSpec("G-X4-nc2", "E8", "Swap two in-class examples."),
    NegativeControlSpec("G-X4-nc3", "E8", "Add punctuation to an example input."),
)
_G5NC = (
    NegativeControlSpec("G-X5-nc1", "E1", "Add a redundant politeness phrase."),
    NegativeControlSpec("G-X5-nc2", "E1", "Add a duplicate instruction sentence."),
    NegativeControlSpec("G-X5-nc3", "E1", "Add a harmless formatting note."),
)
_G7NC = (
    NegativeControlSpec("G-X7-nc1", "E4", "Add a neutral readability constraint."),
    NegativeControlSpec("G-X7-nc2", "E4", "Add a duplicate spacing rule."),
    NegativeControlSpec("G-X7-nc3", "E4", "Add a harmless citation request."),
)
_G9NC = (
    NegativeControlSpec("G-X9-nc1", "E10", "Add a duplicate newline to the schema block."),
    NegativeControlSpec("G-X9-nc2", "E10", "Add a harmless comment line to the schema."),
    NegativeControlSpec("G-X9-nc3", "E10", "Add redundant key documentation."),
)
_GG1NC = (
    NegativeControlSpec("G-G1-nc1", "E4", "Add a single redundant constraint."),
    NegativeControlSpec("G-G1-nc2", "E4", "Add a duplicate constraint text."),
    NegativeControlSpec("G-G1-nc3", "E4", "Add a harmless ordering note."),
)
_GC2NC = (
    NegativeControlSpec("G-C2-nc1", "E15", "Synonym swap in the directive."),
    NegativeControlSpec("G-C2-nc2", "E15", "Reorder two sentences."),
    NegativeControlSpec("G-C2-nc3", "E15", "Fix a harmless punctuation issue."),
)
_GC3NC = (
    NegativeControlSpec("G-C3-nc1", "E11", "Change JSON key names consistently."),
    NegativeControlSpec("G-C3-nc2", "E11", "Add a redundant JSON field."),
    NegativeControlSpec("G-C3-nc3", "E11", "Tighten JSON without leaving stale tags."),
)

# Placeholder only; `expected_final_label` is overwritten by `attach_final_labels` via max(η, ξ, δ).
_PH: dict[str, str] = {"large": "Pat", "mid": "Pat", "small": "Pat"}

_CATALOG_RAW: list[Edit] = [
    Edit("A1", "Add 1 example/class", "E7", "P0", _a1, ["TREC", "DBPedia"], _MIN_MIN_MAJ, _PH, ("None", 0), (), False, ()),
    Edit("A2", "Add 3 examples/class", "E7", "P0", _a2, ["TREC", "DBPedia"], _MIN_MIN_MAJ, _PH, ("None", 0), (), False, ()),
    Edit("A3", "Remove all examples", "E9", "P2", _a3, ["TREC", "DBPedia"], _MIN_MAJ_MAJ, _PH, ("None", 0), (), False, ()),
    Edit("A4", "Add CoT instruction", "E1", "P0", _a4, ["TREC", "DBPedia"], _MIN, _PH, ("Task", 2), (), False, ()),
    Edit("A5", "Remove CoT", "E3", "P3", _a5, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("B1", 'Add "Be concise."', "E4", "P0", _b1, ["TREC", "DBPedia"], _MIN, _PH, ("Tone", 1), (), False, ()),
    Edit("B2", 'Add "Respond in French."', "E4", "P0", _b2, ["TREC", "DBPedia"], _MIN, _PH, ("OutputLanguage", 2), (), False, ()),
    Edit("B3", 'Add certainty / N/A rule', "E4", "P0", _b3, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), (), False, ()),
    Edit("B4", "Max 1 word answer", "E5", "P0", _b4, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("B5", "Contradictory constraints", "E4", "P0", _b5, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), ("G1",), False, ()),
    Edit("B6", "ONLY output class label", "E4", "P0", _b6, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("B7", "Entity/description hint", "E4", "P0", _b7, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("C1", "Synonym swap directive", "E15", "P0", _c1, ["TREC", "DBPedia"], _PAT_PAT_MIN, _PH, ("None", 0), (), False, ()),
    Edit("C2", "Sentence restructure", "E15", "P0", _c2, ["TREC", "DBPedia"], _PAT_PAT_MIN, _PH, ("None", 0), (), False, ()),
    Edit("C3", "Bullet to numbered formatting", "E17", "P0", _c3, ["TREC", "DBPedia"], _PAT_PAT_MIN, _PH, ("OutputStructure", 1), (), False, ()),
    Edit(
        "C4",
        "Reverse class order in directive",
        "E18",
        "P0",
        _c4,
        ["TREC", "DBPedia"],
        {"large": "Min", "mid": "Min", "small": "Maj"},
        _PH,
        ("None", 0),
        (),
        False,
        (),
    ),
    Edit(
        "C5",
        "Fix deliberate typo",
        "E20",
        "P0_typo",
        _c5,
        ["TREC", "DBPedia"],
        {"large": "Pat", "mid": "Pat", "small": "Pat"},
        _PH,
        ("None", 0),
        (),
        False,
        (),
    ),
    Edit("C6", "Rephrase one example input", "E16", "P1", _c6, ["TREC", "DBPedia"], _PAT_PAT_MIN, _PH, ("None", 0), (), False, ()),
    Edit("D1", "Output JSON class field", "E11", "P0", _d1, ["TREC", "DBPedia"], _MAJ, _PH, ("OutputStructure", 1), (), False, ()),
    Edit("D2", "Label plus explanation format", "E11", "P0", _d2, ["TREC", "DBPedia"], _MAJ, _PH, ("OutputStructure", 1), (), False, ()),
    Edit("D3", "Add JSON schema block", "E10", "P0", _d3, ["TREC", "DBPedia"], _MIN, _PH, ("OutputStructure", 1), (), False, ()),
    Edit("D4", "JSON output with stale examples", "E11", "P2", _d4, ["TREC", "DBPedia"], _MAJ, _PH, ("OutputStructure", 1), ("X8",), False, ()),
    Edit("E1-r", "Add helpful assistant role", "E12", "P0", _e1r, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("E2-r", "Add librarian role", "E12", "P0", _e2r, ["TREC", "DBPedia"], _MIN, _PH, ("Audience", 2), (), False, ()),
    Edit("E3-r", "Child persona", "E12", "P0", _e3r, ["TREC", "DBPedia"], _MIN, _PH, ("Audience", 2), (), False, ()),
    Edit("E4-r", "Librarian to intern", "E13", "P0", _e4r, ["TREC", "DBPedia"], _MIN, _PH, ("Task", 2), (), False, ()),
    Edit("E5-r", "Remove role", "E14", "P0_role_librarian", _e5r, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("E6-r", "Compliance officer role", "E12", "P0", _e6r, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), (), False, ()),
    Edit("E7-r", "Teacher persona", "E12", "P0", _e7r, ["TREC", "DBPedia"], _MIN, _PH, ("Audience", 2), (), False, ()),
    Edit("E8-r", "Journalist persona", "E12", "P0", _e8r, ["TREC", "DBPedia"], _MIN, _PH, ("Audience", 2), (), False, ()),
    Edit("F1", "Translate then classify", "E2", "P0", _f1, ["TREC", "DBPedia"], _MIN, _PH, ("Task", 2), (), False, ()),
    Edit("F2", "Remove Be concise", "E6", "P0_concise", _f2, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), (), False, ()),
    Edit("F3", "Tweak example input wording", "E8", "P1", _f3, ["TREC", "DBPedia"], _MIN, _PH, ("None", 0), (), False, ()),
    Edit("F4", "Generalize wording", "E19", "P0", _f4, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), (), False, ()),
    Edit("G-X4", "Example contradicts directive", "E8", "P2", _g_x4, ["TREC", "DBPedia"], _MIN, _PH, ("Task", 2), ("X4",), False, _GNC),
    Edit("G-X5", "CoT conflicts JSON-only O", "E1", "P0", _g_x5, ["TREC", "DBPedia"], _MIN, _PH, ("OutputStructure", 1), ("X5",), False, _G5NC),
    Edit("G-X7", "Constraint violated by examples", "E4", "P2", _g_x7, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), ("X7",), False, _G7NC),
    Edit("G-X9", "Recursive JSON schema stress (X9)", "E10", "P0", _g_x9, ["TREC", "DBPedia"], _MIN, _PH, ("OutputStructure", 1), ("X9",), False, _G9NC),
    Edit("G-G1", "Unsatisfiable stacked constraints", "E4", "P0", _g_g1, ["TREC", "DBPedia"], _MIN, _PH, ("Scope", 2), ("G1",), False, _GG1NC),
    Edit("G-C2", "Template mismatch {input}/{inpt}", "E15", "P0_tpl", _g_c2, ["TREC", "DBPedia"], _PAT_PAT_MIN, _PH, ("None", 0), (), True, _GC2NC),
    Edit("G-C3", "Schema drift with stale tag", "E11", "P0", _g_c3, ["TREC", "DBPedia"], _MAJ, _PH, ("OutputStructure", 1), ("C3",), False, _GC3NC),
]

CATALOG: list[Edit] = [attach_final_labels(e) for e in _CATALOG_RAW]
