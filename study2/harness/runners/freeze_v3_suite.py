#!/usr/bin/env python3
"""Write WITNESS_SUITE_V3.csv and WITNESS_SUITE_V3_FREEZE.json with SHA256s.

Does not execute cases. Does not inspect PromptVer. Does not overwrite V1/V2.
"""
from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H = ROOT / "_work" / "harnesses_v3"


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    h.update(p.read_bytes())
    return h.hexdigest()


def collect_fixtures() -> list[dict[str, str]]:
    rows = []
    for p in sorted(H.rglob("*")):
        if p.is_file() and p.name != "__pycache__":
            rel = p.relative_to(ROOT).as_posix()
            rows.append({"path": rel, "sha256": sha256_file(p), "bytes": str(p.stat().st_size)})
    return rows


CASES = [
    {
        "case_id": "OH-001",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 1,
        "planned_E_per_arm": 0,
        "fidelity": "DETERMINISTIC_CONTRACT",
        "witness_id": "converter_security_param_gate",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "MSWE-001",
        "action": "REJECT",
        "self_review": "REJECT_NOT_SUPPORTED_BY_CONTEXT",
        "execute": "NO",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 0,
        "planned_E_per_arm": 0,
        "fidelity": "NONE",
        "witness_id": "none",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "DEEP-01",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 15,
        "planned_E_per_arm": 0,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "official_policy_memory_tests",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "GOOSE-01",
        "action": "REJECT",
        "self_review": "REJECT_NOT_SUPPORTED_BY_CONTEXT",
        "execute": "NO",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 0,
        "planned_E_per_arm": 0,
        "fidelity": "NONE",
        "witness_id": "none",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "GEMINI-01",
        "action": "KEEP",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 6,
        "planned_E_per_arm": 0,
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "witness_id": "gitRepo_prompted_unprompted",
        "kept_from_v2": "YES",
    },
    {
        "case_id": "GEMINI-03",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "witness_id": "redundant_casts_split_L_C",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "CLINE-01",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "format_example_report",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "CLINE-02",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "EXTENSION",
        "extension_predefined": "YES",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 10,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "independent_two_file_parallel_E",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "SMOL-01",
        "action": "KEEP",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 1,
        "planned_E_per_arm": 0,
        "fidelity": "DETERMINISTIC_CONTRACT",
        "witness_id": "managed_agent_unique_render",
        "kept_from_v2": "YES",
    },
    {
        "case_id": "AIDER-05",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "unique_search_replace_beta",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "QWEN-01",
        "action": "KEEP",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 1,
        "planned_E_per_arm": 0,
        "fidelity": "DETERMINISTIC_CONTRACT",
        "witness_id": "forceFullProtocol_markers",
        "kept_from_v2": "YES",
    },
    {
        "case_id": "VIBE-01",
        "action": "KEEP",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 1,
        "planned_E_per_arm": 0,
        "fidelity": "DETERMINISTIC_CONTRACT",
        "witness_id": "never_commit_render",
        "kept_from_v2": "YES",
    },
    {
        "case_id": "AIDERDESK-01",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "nimbus_agents_md",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "GAIA-01",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "CROSS_EXECUTOR_REPLICATION",
        "witness_id": "prescan_framing_37_640_88",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "LETTA-01",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 0,
        "fidelity": "NATIVE_FAMILY_REPLICATION",
        "witness_id": "verbatim_identifier_summary",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "PRAGENT-01",
        "action": "KEEP",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "PRESERVATION",
        "extension_predefined": "NO",
        "planned_L_per_arm": 1,
        "planned_E_per_arm": 0,
        "fidelity": "DETERMINISTIC_CONTRACT",
        "witness_id": "extra_instructions_render",
        "kept_from_v2": "YES",
    },
    {
        "case_id": "GEMINI-15728",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "EXTENSION",
        "extension_predefined": "YES",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 10,
        "fidelity": "PROJECT_NATIVE_REPLICATION",
        "witness_id": "opaque_skill_metadata",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "GEMINI-16394",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "EXTENSION",
        "extension_predefined": "YES",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 10,
        "fidelity": "PROJECT_NATIVE_REPLICATION",
        "witness_id": "picnic_check_init_package_cjs",
        "kept_from_v2": "NO",
    },
    {
        "case_id": "GEMINI-16232",
        "action": "REDESIGN",
        "self_review": "READY_TO_EXECUTE",
        "execute": "YES",
        "context_class": "EXTENSION",
        "extension_predefined": "YES",
        "planned_L_per_arm": 10,
        "planned_E_per_arm": 10,
        "fidelity": "PROJECT_NATIVE_REPLICATION",
        "witness_id": "pr_search_and_conventional_gh",
        "kept_from_v2": "NO",
    },
]


def main() -> None:
    fixtures = collect_fixtures()
    fields = list(CASES[0].keys())
    csv_path = ROOT / "WITNESS_SUITE_V3.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(CASES)
    freeze = {
        "study_version": "V3",
        "frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "promptver_inspected": False,
        "v1_v2_overwritten": False,
        "oracle_thresholds_unchanged": True,
        "ready_count": sum(1 for c in CASES if c["self_review"] == "READY_TO_EXECUTE"),
        "rejected_count": sum(1 for c in CASES if c["execute"] == "NO"),
        "cases": CASES,
        "fixtures": fixtures,
        "doc_hashes": {},
    }
    for name in (
        "WITNESS_SUITE_V3.md",
        "WITNESS_SUITE_V3.csv",
        "WITNESS_REDESIGN_RATIONALE.md",
    ):
        p = ROOT / name
        if p.exists():
            freeze["doc_hashes"][name] = sha256_file(p)
    json_path = ROOT / "WITNESS_SUITE_V3_FREEZE.json"
    json_path.write_text(json.dumps(freeze, indent=2), encoding="utf-8")
    freeze["doc_hashes"]["WITNESS_SUITE_V3_FREEZE.json"] = sha256_file(json_path)
    json_path.write_text(json.dumps(freeze, indent=2), encoding="utf-8")
    print("FROZE", csv_path, "fixtures", len(fixtures), "ready", freeze["ready_count"])


if __name__ == "__main__":
    main()
