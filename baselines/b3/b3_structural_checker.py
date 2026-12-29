# -*- coding: utf-8 -*-
"""B3 STRUCTURAL_CHECKER — deterministic non-LLM baseline (frozen before human eval).

Inspects only explicit structural/contract differences in OLD/NEW artifacts.
Does not use human, intended, empirical, or PromptVer labels.
"""
from __future__ import annotations

import json
import re
from typing import Any

# Freeze note: rule set derived from PromptVer compatibility definition, not benchmark answers.
B3_RULESET_ID = "B3_STRUCTURAL_CHECKER_v1"
B3_RULES_DOC = """
B3 STRUCTURAL_CHECKER rules (deterministic):

MAJOR evidence (any triggers MAJOR):
M1. Template variables: required placeholder set removed/renamed/added incompatibly
    ({{var}} / {var} / <VAR> patterns extracted from rendered+structured text).
M2. Output schema JSON: required property removed/renamed; incompatible required type;
    additionalProperties tightened from true→false with new required exclusions;
    required array items removed.
M3. Output schema / format string: parser-visible format change text↔json/yaml/xml
    when both sides declare a format.
M4. Label-space: explicit allowed label enumeration shrinks or renames labels
    (detected from constraints/directive lines listing labels).
M5. Required output field named in directive/constraints removed in NEW.

MINOR evidence (only if no MAJOR):
N1. Output schema: optional property added; required set unchanged; types compatible.
N2. Label-space: compatible extension (new labels added; old labels retained).
N3. Explicit optional extension language in constraints without removing old contract.

Otherwise PATCH.
"""

_TMPL_PATTERNS = [
    re.compile(r"\{\{\s*([A-Za-z_][A-Za-z0-9_]*)\s*\}\}"),
    re.compile(r"(?<!\{)\{([A-Za-z_][A-Za-z0-9_]*)\}(?!\})"),
    re.compile(r"<([A-Z][A-Z0-9_]*)>"),
]
_LABEL_LINE = re.compile(
    r"(?i)(?:labels?|categories|classes)\s*[:=]\s*(.+)$"
)
_FORMAT_HINT = re.compile(r"(?i)\b(json|yaml|xml|csv|plain\s*text|single[- ]line)\b")


def _as_text(x: Any) -> str:
    if x is None:
        return ""
    if isinstance(x, str):
        return x
    return json.dumps(x, ensure_ascii=False)


def _collect_text(art: dict[str, Any], rendered: str) -> str:
    parts = [
        rendered or "",
        _as_text(art.get("role")),
        _as_text(art.get("directive")),
        _as_text(art.get("constraints")),
        _as_text(art.get("examples")),
        _as_text(art.get("output_schema")),
    ]
    return "\n".join(parts)


def extract_template_vars(text: str) -> set[str]:
    out: set[str] = set()
    for pat in _TMPL_PATTERNS:
        out.update(pat.findall(text))
    return out


def _parse_schema(schema: Any) -> dict[str, Any] | None:
    if isinstance(schema, dict):
        return schema
    if isinstance(schema, str):
        s = schema.strip()
        if s.startswith("{") and s.endswith("}"):
            try:
                obj = json.loads(s)
                return obj if isinstance(obj, dict) else None
            except json.JSONDecodeError:
                return None
    return None


def _schema_major_minor(old_s: dict[str, Any], new_s: dict[str, Any]) -> tuple[list[str], list[str]]:
    major: list[str] = []
    minor: list[str] = []
    old_req = set(old_s.get("required") or [])
    new_req = set(new_s.get("required") or [])
    old_props = old_s.get("properties") if isinstance(old_s.get("properties"), dict) else {}
    new_props = new_s.get("properties") if isinstance(new_s.get("properties"), dict) else {}
    # removed required
    for name in sorted(old_req - new_req):
        major.append(f"M2:required_removed:{name}")
    # renamed heuristic: required missing but similar key — treated as remove+add → MAJOR if old required gone
    for name in sorted(old_req & new_req):
        ot = (old_props.get(name) or {}).get("type") if isinstance(old_props.get(name), dict) else None
        nt = (new_props.get(name) or {}).get("type") if isinstance(new_props.get(name), dict) else None
        if ot and nt and ot != nt:
            major.append(f"M2:required_type_changed:{name}:{ot}->{nt}")
    for name in sorted(old_req):
        if name not in new_props and name in old_props:
            major.append(f"M2:required_property_absent:{name}")
    # additionalProperties tighten
    oap, nap = old_s.get("additionalProperties"), new_s.get("additionalProperties")
    if oap is True and nap is False:
        major.append("M2:additionalProperties_true_to_false")
    # optional additions
    for name in sorted(set(new_props) - set(old_props)):
        if name not in new_req:
            minor.append(f"N1:optional_property_added:{name}")
        elif name not in old_req:
            # new required field → MAJOR for consumers of old
            major.append(f"M2:required_property_added:{name}")
    return major, minor


def _extract_labels(text: str) -> set[str] | None:
    labels: set[str] = set()
    found = False
    for line in text.splitlines():
        m = _LABEL_LINE.search(line.strip())
        if not m:
            continue
        found = True
        chunk = m.group(1)
        for tok in re.split(r"[,|;/]| or | and ", chunk):
            tok = tok.strip().strip("`\"'[]() ")
            if tok and len(tok) < 40 and re.match(r"^[A-Za-z0-9_\-]+$", tok):
                labels.add(tok.lower())
    return labels if found and labels else None


def _format_tokens(text: str) -> set[str]:
    return {m.group(1).lower().replace(" ", "") for m in _FORMAT_HINT.finditer(text)}


def classify_edit(
    *,
    old_art: dict[str, Any],
    new_art: dict[str, Any],
    old_rendered: str,
    new_rendered: str,
) -> dict[str, Any]:
    old_t = _collect_text(old_art or {}, old_rendered or "")
    new_t = _collect_text(new_art or {}, new_rendered or "")
    fired_major: list[str] = []
    fired_minor: list[str] = []

    # M1 template vars
    ov, nv = extract_template_vars(old_t), extract_template_vars(new_t)
    if ov != nv:
        removed = sorted(ov - nv)
        added = sorted(nv - ov)
        if removed or added:
            # any change to required-looking template set → MAJOR (conservative)
            fired_major.append(f"M1:template_vars_changed:removed={removed}:added={added}")

    # M2/N1 schema
    oschema = _parse_schema((old_art or {}).get("output_schema"))
    nschema = _parse_schema((new_art or {}).get("output_schema"))
    if oschema is not None and nschema is not None:
        maj, minr = _schema_major_minor(oschema, nschema)
        fired_major.extend(maj)
        fired_minor.extend(minr)
    elif oschema is not None and nschema is None:
        # schema object → free text description: possible format break
        if isinstance((new_art or {}).get("output_schema"), str):
            fired_major.append("M3:schema_object_to_non_json_string")

    # M3 format hints
    ofmt, nfmt = _format_tokens(old_t), _format_tokens(new_t)
    structured = {"json", "yaml", "xml"}
    if (ofmt & structured) and (nfmt & structured) and (ofmt & structured) != (nfmt & structured):
        fired_major.append(f"M3:format_change:{sorted(ofmt)}->{sorted(nfmt)}")
    elif (ofmt & structured) and not (nfmt & structured) and "plaintext" in nfmt:
        fired_major.append("M3:structured_to_plaintext")

    # M4 labels
    olab, nlab = _extract_labels(old_t), _extract_labels(new_t)
    if olab is not None and nlab is not None:
        if not olab.issubset(nlab):
            fired_major.append(f"M4:label_space_incompatible:lost={sorted(olab - nlab)}")
        elif nlab - olab:
            fired_minor.append(f"N2:label_space_extended:added={sorted(nlab - olab)}")

    if fired_major:
        label = "MAJOR"
    elif fired_minor:
        label = "MINOR"
    else:
        label = "PATCH"

    return {
        "predicted_semver": label,
        "ruleset_id": B3_RULESET_ID,
        "major_rules_fired": fired_major,
        "minor_rules_fired": fired_minor,
    }
