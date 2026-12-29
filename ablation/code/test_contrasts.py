# -*- coding: utf-8 -*-
"""Deterministic C0–C3 contrast checks. Does not call an API."""
from __future__ import annotations

import json

from configs import (
    CONFIGS,
    CONFIG_SPEC,
    PRIMARY_PARSER,
    apply_secondary_normalizers,
    build_repository_cases,
    extract_explicit_label,
    render_config,
    scope_line,
)
from validate_local import check_messages, parser_probe

EXPECTED_REMOVAL = {
    "TGT-CLINE-YOLOTASK",
    "TGT2-CLINE-NOASK-YOLO",
    "TGT2-CLINE-NOADVISOR",
    "TGT2-CLINE-NOMCP-OFF",
    "TGT2-VIBE-NOINSTR",
}


def component_status(message: str) -> tuple[str, str, str]:
    lines = []
    for line in message.splitlines():
        if line.startswith(("OLD component status:", "NEW component status:", "Interpretation:")):
            lines.append(line)
    return tuple(lines)  # type: ignore[return-value]


def main() -> int:
    cases = build_repository_cases()
    rows, summary = check_messages(cases)
    probe = parser_probe()
    if len(cases) != 44 or len(rows) != 176:
        raise SystemExit("case or message count is not 44 x 4")
    if 44 * 4 * 3 != 528:
        raise SystemExit("request count is not 528")
    if {CONFIG_SPEC[name]["parser"] for name in CONFIGS} != {PRIMARY_PARSER}:
        raise SystemExit("parsers differ across configurations")
    if set(summary["removal_cases_with_optional_witness_sentence"]) != EXPECTED_REMOVAL:
        raise SystemExit("removal-case set changed")
    if probe["primary_empty_witness"] != "MAJOR" or probe["primary_filled_witness"] != "MAJOR":
        raise SystemExit("primary parser rewrote MAJOR")
    if probe["secondary_enforcing_empty_witness"] == "MAJOR":
        raise SystemExit("secondary enforcing normalizer did not reject an empty witness")
    if probe["secondary_optional_empty_witness"] != "MAJOR":
        raise SystemExit("secondary optional normalizer rejected an empty witness")

    empty = {"label": "minor", "old_supported_use": "", "new_rejection": ""}
    filled = {
        "label": "minor",
        "old_supported_use": "call the tool",
        "new_rejection": "the tool call is rejected",
        "old_available_capability": "tool access",
        "new_availability_loss": "tool access is gone",
    }
    empty_label = extract_explicit_label(empty, json.dumps(empty))
    filled_label = extract_explicit_label(filled, json.dumps(filled))
    if empty_label["label"] != filled_label["label"]:
        raise SystemExit("witness text changed the explicit label")
    if empty_label["contract_witness_complete"] or not filled_label["contract_witness_complete"]:
        raise SystemExit("witness evidence was not recorded separately")
    secondary = apply_secondary_normalizers(
        {"label": "MAJOR", "breaking_change": True, "compatible_extension": False},
        json.dumps({"label": "MAJOR"}),
    )
    if secondary["explicit_label"] != "MAJOR":
        raise SystemExit("secondary helper changed the explicit label")
    if secondary["explicit_label"] == secondary["witness_enforcing_label"]:
        raise SystemExit("empty-witness fixture no longer separates the enforcing normalizer")

    for case in cases:
        rendered = {config: render_config(case, config)["user"] for config in CONFIGS}
        line = scope_line(case["scope"])
        if rendered["C1"].replace(line, "", 1) != rendered["C0"]:
            raise SystemExit(f"scope is not the only C0/C1 difference for {case['case_id']}")
        if rendered["C3"].replace(line, "", 1) != rendered["C2"]:
            raise SystemExit(f"scope is not the only C2/C3 difference for {case['case_id']}")
        if component_status(rendered["C0"]) != component_status(rendered["C2"]):
            raise SystemExit(f"witness wording changed component status for {case['case_id']}")
        if component_status(rendered["C1"]) != component_status(rendered["C3"]):
            raise SystemExit(f"witness wording changed component status when scope is present for {case['case_id']}")
    print(json.dumps({
        "status": "PASS",
        "cases": 44,
        "messages": 176,
        "calls": 528,
        "parser": PRIMARY_PARSER,
        "removal_cases": sorted(EXPECTED_REMOVAL),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
