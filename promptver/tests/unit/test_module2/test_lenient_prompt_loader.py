"""Tests for best-effort / lenient prompt YAML loading."""

from pathlib import Path

from modules.module2_yaml_parser.lenient_prompt_loader import (
    lenient_parse_prompt_text,
    parse_prompt_file_best_effort,
    parse_yaml_text_best_effort,
)


BROKEN_PROMPT = """\
system: You are a contract analysis assistant for a B2B SaaS platform.
 Extract the key commercial terms from the provided contract.
'Extract at minimum: payment terms, liability cap, termination notice
  period, auto-renewal clause, and governing law.

  If a term is not present in the contract, mark it as "not specified."

  Use standard legal shorthand where appropriate (e.g., "Net 30", "mutual termination").'
examples: 'Input: example'
"""


VALID_PROMPT = """\
system: You are helpful.
instruction: Be concise.
constraints: No harmful content.
"""


def test_lenient_recovers_broken_layout():
    doc = lenient_parse_prompt_text(BROKEN_PROMPT)
    assert doc.system == "You are a contract analysis assistant for a B2B SaaS platform."
    assert doc.instruction == "Extract the key commercial terms from the provided contract."
    assert "payment terms" in (doc.constraints or "")
    assert "not specified" in (doc.constraints or "")


def test_best_effort_uses_strict_for_valid_yaml(tmp_path: Path):
    path = tmp_path / "ok.yaml"
    path.write_text(VALID_PROMPT, encoding="utf-8")
    doc, used_lenient, msg = parse_prompt_file_best_effort(path)
    assert not used_lenient
    assert msg is None
    assert doc.system == "You are helpful."
    assert doc.instruction == "Be concise."


def test_parse_yaml_text_best_effort_for_broken_string():
    doc, used_lenient = parse_yaml_text_best_effort(BROKEN_PROMPT)
    assert used_lenient
    assert doc.instruction == "Extract the key commercial terms from the provided contract."


def test_best_effort_falls_back_for_broken_yaml(tmp_path: Path):
    path = tmp_path / "broken.yaml"
    path.write_text(BROKEN_PROMPT, encoding="utf-8")
    doc, used_lenient, msg = parse_prompt_file_best_effort(path)
    assert used_lenient
    assert msg
    assert doc.instruction == "Extract the key commercial terms from the provided contract."
