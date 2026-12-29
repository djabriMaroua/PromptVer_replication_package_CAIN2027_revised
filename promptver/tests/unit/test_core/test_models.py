"""Unit tests for core.models."""

import pytest
from core.models import PromptDocument, DiffResult


def test_prompt_document_defaults():
    doc = PromptDocument(id="x", name="X", system="Hi")
    assert doc.id == "x"
    assert doc.instruction is None


def test_diff_result():
    r = DiffResult(prompt_id="p1", operators=["E3"], risk_score=0.5)
    assert r.risk_score == 0.5
