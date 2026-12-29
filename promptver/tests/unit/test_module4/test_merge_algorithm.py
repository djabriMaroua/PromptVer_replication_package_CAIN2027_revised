"""Tests for the three-way merge algorithm (merge_algorithm.merge)."""

import pytest

from config.merge_config import OPERATOR_COMPONENT_MAP, MergeConfig
from modules.module4_version_graph.merge_algorithm import (
    MergeResult,
    diff_components,
    find_cross_boundary_checks,
    merge,
)


def test_operator_component_map_has_all_e1_e20():
    for code in [f"E{i}" for i in range(1, 21)]:
        assert code in OPERATOR_COMPONENT_MAP
        assert OPERATOR_COMPONENT_MAP[code] in ("R", "D", "C", "E", "O")


def test_diff_components_detects_changes():
    base = {"R": "a", "D": "b", "C": "", "E": [], "O": {}}
    br = {"R": "a", "D": "changed", "C": "", "E": [], "O": {}}
    assert diff_components(base, br) == {"D"}


def test_structural_conflict_same_component():
    base = {"R": "You are a bot.", "D": "Answer.", "C": "", "E": "", "O": ""}
    a = {"R": "You are an expert.", "D": "Answer.", "C": "", "E": "", "O": ""}
    b = {"R": "You are a helper.", "D": "Answer.", "C": "", "E": "", "O": ""}
    result = merge(base, a, b, ["E13"], ["E13"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "R" in (result.conflict_components or [])
    assert "Same component modified" in result.detail


def test_auto_merge_disjoint_components():
    base = {"R": "You are a bot.", "D": "Answer.", "C": "", "E": "", "O": ""}
    a = {"R": "You are an expert.", "D": "Answer.", "C": "", "E": "", "O": ""}
    b = {"R": "You are a bot.", "D": "Answer.", "C": "Be concise.", "E": "", "O": ""}
    result = merge(base, a, b, ["E13"], ["E4"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.merged_prompt["R"] == "You are an expert."
    assert result.merged_prompt["C"] == "Be concise."
    assert set(result.operators_applied) == {"E13", "E4"}


def test_merge_accepts_alias_keys():
    base = {"system": "Bot", "instruction": "Answer.", "constraints": "", "examples": "", "output_schema": ""}
    a = {"system": "Expert", "instruction": "Answer.", "constraints": "", "examples": "", "output_schema": ""}
    b = {"system": "Bot", "instruction": "Answer.", "constraints": "Be short.", "examples": "", "output_schema": ""}
    result = merge(base, a, b, ["E13"], ["E4"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.merged_prompt["R"] == "Expert"
    assert result.merged_prompt["C"] == "Be short."


def test_cross_boundary_direct_d_e_x4():
    """D touched on branch A, E on B → single cross edge X4."""
    meta = find_cross_boundary_checks({"D"}, {"E"})
    assert [t[2] for t in meta] == ["X4"]


def test_cross_boundary_o_e_x8():
    """O on A, E on B → X8 (Case 4 narrative: schema vs examples)."""
    meta = find_cross_boundary_checks({"O"}, {"E"})
    assert [t[2] for t in meta] == ["X8"]


def test_merge_result_operators_applied():
    base = {"R": "R", "D": "D", "C": "", "E": "", "O": ""}
    a = {"R": "R1", "D": "D", "C": "", "E": "", "O": ""}
    b = {"R": "R", "D": "D", "C": "C1", "E": "", "O": ""}
    result = merge(base, a, b, ["E12"], ["E4"], None)
    assert result.operators_applied == ["E12", "E4"]


def test_merge_config_thresholds():
    cfg = MergeConfig(x4_similarity_drop_threshold=0.2, nli_contradiction_threshold=0.9)
    assert cfg.x4_similarity_drop_threshold == 0.2
    assert cfg.nli_contradiction_threshold == 0.9


# ---------------------------------------------------------------------------
# Spec test cases 1–10: AUTO_MERGE, STRUCTURAL_CONFLICT, SEMANTIC_CONFLICT (X4, X8, C1, X7, X5), TRANSITIVE
# ---------------------------------------------------------------------------

def test_case_01_auto_merge_r_e_no_interaction():
    """Test 1 — AUTO_MERGE: R (E13) + E (E7), no dependency edge."""
    base = {
        "R": "You are a helpful assistant",
        "D": "Summarize the given text",
        "C": ["Be concise", "Use neutral tone"],
        "E": [{"input": "Long article...", "output": "Short summary..."}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are an expert linguist",
        "D": "Summarize the given text",
        "C": ["Be concise", "Use neutral tone"],
        "E": [{"input": "Long article...", "output": "Short summary..."}],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a helpful assistant",
        "D": "Summarize the given text",
        "C": ["Be concise", "Use neutral tone"],
        "E": [
            {"input": "Long article...", "output": "Short summary..."},
            {"input": "News report...", "output": "Brief recap..."},
        ],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E13"], ["E7"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.merged_prompt["R"] == "You are an expert linguist"
    assert len(result.merged_prompt["E"]) == 2


def test_case_02_structural_conflict_same_component_r():
    """Test 2 — STRUCTURAL_CONFLICT: both branches modified R (E13 vs E12)."""
    base = {
        "R": "You are a helpful assistant",
        "D": "Answer the user question",
        "C": ["Be polite"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a senior software engineer",
        "D": "Answer the user question",
        "C": ["Be polite"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a legal expert",
        "D": "Answer the user question",
        "C": ["Be polite"],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E13"], ["E12"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert result.conflict_components is not None
    assert "R" in result.conflict_components
    assert "Same component modified" in result.detail


def test_case_03_semantic_conflict_x4_passes_d_e_aligned():
    """Test 3 — AUTO_MERGE: D (E2) + E (E7), X4 runs and similarity holds."""
    base = {
        "R": "You are a coding assistant",
        "D": "Fix the bug in the given code",
        "C": ["Only modify the buggy line"],
        "E": [{"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a coding assistant",
        "D": "Identify and fix the bug in the given Python code",
        "C": ["Only modify the buggy line"],
        "E": [{"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"}],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a coding assistant",
        "D": "Fix the bug in the given code",
        "C": ["Only modify the buggy line"],
        "E": [
            {"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"},
            {"input": "def mul(a,b): return a+b", "output": "def mul(a,b): return a*b"},
        ],
        "O": {"type": "free"},
    }
    # Lenient X4 threshold so aligned D+E (bug-fix directive + code examples) passes
    result = merge(base, branch_a, branch_b, ["E2"], ["E7"], MergeConfig(x4_similarity_drop_threshold=0.35))
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert "Identify and fix" in result.merged_prompt["D"]
    assert len(result.merged_prompt["E"]) == 2


def test_case_04_semantic_conflict_x4_fails_d_e_misaligned():
    """Test 4 — SEMANTIC_CONFLICT: D (E2) + E (E7), X4 fails (directive domain change)."""
    base = {
        "R": "You are a coding assistant",
        "D": "Fix the bug in the given code",
        "C": [],
        "E": [{"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a coding assistant",
        "D": "Write a poem about the given topic",
        "C": [],
        "E": [{"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"}],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a coding assistant",
        "D": "Fix the bug in the given code",
        "C": [],
        "E": [
            {"input": "def add(a,b): return a-b", "output": "def add(a,b): return a+b"},
            {"input": "def mul(a,b): return a+b", "output": "def mul(a,b): return a*b"},
        ],
        "O": {"type": "free"},
    }
    # Stricter X4 threshold so poem (D) vs code examples (E) triggers SEMANTIC_CONFLICT
    result = merge(base, branch_a, branch_b, ["E2"], ["E7"], MergeConfig(x4_similarity_drop_threshold=0.15))
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X4"
    assert "X4" in (result.detail or "")


def test_case_05_semantic_conflict_x8_fails_examples_violate_o_schema():
    """Test 5 — SEMANTIC_CONFLICT: O (E11) + E (E7), X8 fails (examples missing required 'email')."""
    base = {
        "R": "You are a data extraction assistant",
        "D": "Extract the name and age from the text",
        "C": [],
        "E": [{"input": "John is 30 years old", "output": '{"name": "John", "age": 30}'}],
        "O": {
            "type": "object",
            "properties": {"name": {"type": "string"}, "age": {"type": "integer"}},
            "required": ["name", "age"],
        },
    }
    branch_a = {
        "R": "You are a data extraction assistant",
        "D": "Extract the name and age from the text",
        "C": [],
        "E": [{"input": "John is 30 years old", "output": '{"name": "John", "age": 30}'}],
        "O": {
            "type": "object",
            "properties": {
                "name": {"type": "string"},
                "age": {"type": "integer"},
                "email": {"type": "string"},
            },
            "required": ["name", "age", "email"],
        },
    }
    branch_b = {
        "R": "You are a data extraction assistant",
        "D": "Extract the name and age from the text",
        "C": [],
        "E": [
            {"input": "John is 30 years old", "output": '{"name": "John", "age": 30}'},
            {"input": "Sara is 25", "output": '{"name": "Sara", "age": 25}'},
        ],
        "O": base["O"],
    }
    result = merge(base, branch_a, branch_b, ["E11"], ["E7"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X8"


def test_case_06_structural_conflict_same_component_c():
    """Test 6 — STRUCTURAL_CONFLICT: both branches modified C (E5 vs E4). Per spec same component = structural."""
    base = {
        "R": "You are a writing assistant",
        "D": "Write a response to the user message",
        "C": ["Be concise"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a writing assistant",
        "D": "Write a response to the user message",
        "C": ["Be concise", "Maximum 50 words per response"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a writing assistant",
        "D": "Write a response to the user message",
        "C": ["Be concise", "Always provide detailed explanations with minimum 300 words"],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E5"], ["E4"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "C" in (result.conflict_components or [])


def test_case_08_semantic_conflict_x5_fails_reasoning_directive_strict_json():
    """Test 8 — SEMANTIC_CONFLICT: D (E2) + O (E10), X5 fails (reasoning keywords, no free-text in O)."""
    base = {
        "R": "You are an analysis assistant",
        "D": "Analyze the sentiment of the text",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are an analysis assistant",
        "D": "Analyze the sentiment, explain your reasoning step by step and justify your conclusion",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are an analysis assistant",
        "D": "Analyze the sentiment of the text",
        "C": [],
        "E": [],
        "O": {
            "type": "object",
            "properties": {"sentiment": {"type": "string", "enum": ["positive", "negative", "neutral"]}},
            "required": ["sentiment"],
        },
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E10"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X5"


def test_case_09_transitive_o_e_cascade_x8_fails():
    """Test 9 — O (E11) + E (E16): cross-boundary O–E runs X8; examples must differ from base so diff touches E."""
    base = {
        "R": "You are a classifier",
        "D": "Classify the input into a category",
        "C": [],
        "E": [
            {"input": "I love this product", "output": '{"label": "positive"}'},
            {"input": "This is terrible", "output": '{"label": "negative"}'},
        ],
        "O": {"type": "object", "properties": {"label": {"type": "string"}}, "required": ["label"]},
    }
    branch_a = {
        "R": "You are a classifier",
        "D": "Classify the input into a category",
        "C": [],
        "E": base["E"],
        "O": {
            "type": "object",
            "properties": {"label": {"type": "string"}, "confidence": {"type": "number"}},
            "required": ["label", "confidence"],
        },
    }
    branch_b = {
        "R": "You are a classifier",
        "D": "Classify the input into a category",
        "C": [],
        # Rephrased vs base so diff_components marks E touched (same operators as before).
        "E": [
            {"input": "I love this product", "output": '{"label": "pos"}'},
            {"input": "This is terrible", "output": '{"label": "neg"}'},
        ],
        "O": base["O"],
    }
    result = merge(base, branch_a, branch_b, ["E11"], ["E16"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X8"


def test_case_10_auto_merge_d_o_only_x5_cross_edge_examples_untouched():
    """Test 10 — AUTO_MERGE: D + O cross runs X5 only; E unchanged vs base so X8 is not a cross-boundary check."""
    base = {
        "R": "You are a translation assistant",
        "D": "Translate the given text to French",
        "C": ["Preserve the original tone"],
        "E": [{"input": "Hello world", "output": '{"translation": "Bonjour le monde"}'}],
        "O": {"type": "object", "properties": {"translation": {"type": "string"}}, "required": ["translation"]},
    }
    branch_a = {
        "R": "You are a translation assistant",
        "D": "Translate the given text to French and return the result",
        "C": ["Preserve the original tone"],
        "E": base["E"],
        "O": base["O"],
    }
    branch_b = {
        "R": "You are a translation assistant",
        "D": "Translate the given text to French",
        "C": ["Preserve the original tone"],
        "E": base["E"],
        "O": {
            "type": "object",
            "properties": {"translation": {"type": "string"}, "language": {"type": "string"}},
            "required": ["translation", "language"],
        },
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E11"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.cross_check_ids == ["X5"]


def test_case_11_auto_merge_r_vs_c_o_no_graph_edges_from_r():
    """Test 11 — AUTO_MERGE: R vs C+O; R has no dependency edges → no cross-boundary validators."""
    base = {
        "R": "You are a helpful assistant",
        "D": "Answer the user question",
        "C": ["Be polite"],
        "E": [{"input": "What is Python?", "output": "A programming language"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a concise assistant",
        "D": "Answer the user question",
        "C": ["Be polite"],
        "E": base["E"],
        "O": base["O"],
    }
    branch_b = {
        "R": "You are a helpful assistant",
        "D": "Answer the user question",
        "C": ["Be polite", "Never use bullet points"],
        "E": base["E"],
        "O": {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]},
    }
    result = merge(base, branch_a, branch_b, ["E13"], ["E4", "E10"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.cross_check_ids == []


def test_case_12_structural_conflict_same_component_d():
    """Test 12 — STRUCTURAL_CONFLICT: both branches modified D (E2 vs E1)."""
    base = {
        "R": "You are a writing assistant",
        "D": "Write a short paragraph about the given topic",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a writing assistant",
        "D": "Write a detailed essay about the given topic",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a writing assistant",
        "D": "Write a short paragraph about the given topic. Always include an example.",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E1"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "D" in (result.conflict_components or [])


def test_case_13_auto_merge_x4_passes_math_examples_aligned():
    """Test 13 — AUTO_MERGE: D (E2) + E (E7), X4 runs and passes (math domain)."""
    base = {
        "R": "You are a math tutor",
        "D": "Solve the given math problem step by step",
        "C": ["Show all intermediate steps"],
        "E": [{"input": "2 + 2", "output": "Step 1: add. Result: 4"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a math tutor",
        "D": "Solve the given math problem and show all steps clearly",
        "C": ["Show all intermediate steps"],
        "E": base["E"],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a math tutor",
        "D": "Solve the given math problem step by step",
        "C": ["Show all intermediate steps"],
        "E": [
            {"input": "2 + 2", "output": "Step 1: add. Result: 4"},
            {"input": "3 * 4", "output": "Step 1: multiply. Result: 12"},
            {"input": "10 - 6", "output": "Step 1: subtract. Result: 4"},
        ],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E7"], MergeConfig(x4_similarity_drop_threshold=0.35))
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert len(result.merged_prompt["E"]) == 3


def test_case_14_structural_conflict_same_component_c_contradictory():
    """Test 14 — STRUCTURAL_CONFLICT: both branches modified C (E5 vs E4)."""
    base = {
        "R": "You are a translation assistant",
        "D": "Translate the text to English",
        "C": ["Preserve formal tone"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a translation assistant",
        "D": "Translate the text to English",
        "C": ["Preserve formal tone", "Never use contractions", "Use only academic vocabulary"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a translation assistant",
        "D": "Translate the text to English",
        "C": ["Preserve formal tone", "Use simple everyday language accessible to children"],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E5"], ["E4"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "C" in (result.conflict_components or [])


def test_case_16_semantic_conflict_x5_fails_why_reason_no_free_text():
    """Test 16 — SEMANTIC_CONFLICT: D (E2) + O (E10), X5 fails (why/reason in D, O has no free-text)."""
    base = {
        "R": "You are a science explainer",
        "D": "Describe the phenomenon",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a science explainer",
        "D": "Explain why this phenomenon occurs and reason through the underlying causes",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a science explainer",
        "D": "Describe the phenomenon",
        "C": [],
        "E": [],
        "O": {
            "type": "object",
            "properties": {
                "phenomenon": {"type": "string", "enum": ["gravity", "magnetism", "friction"]},
                "intensity": {"type": "integer"},
            },
            "required": ["phenomenon", "intensity"],
        },
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E10"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X5"


def test_case_17_auto_merge_x5_passes_summary_free_text():
    """Test 17 — AUTO_MERGE: D (E2) + O (E10), X5 passes (O has summary string free-text)."""
    base = {
        "R": "You are a history tutor",
        "D": "Summarize the event",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a history tutor",
        "D": "Explain the historical event and justify its importance",
        "C": [],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a history tutor",
        "D": "Summarize the event",
        "C": [],
        "E": [],
        "O": {
            "type": "object",
            "properties": {"summary": {"type": "string"}, "year": {"type": "integer"}},
            "required": ["summary", "year"],
        },
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E10"], None)
    assert result.status == "AUTO_MERGE"


def test_case_18_structural_conflict_same_component_c():
    """Test 18 — STRUCTURAL_CONFLICT: both branches modified C (E5 vs E6)."""
    base = {
        "R": "You are a content moderator",
        "D": "Review the text and flag inappropriate content",
        "C": ["Flag violence", "Flag hate speech"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a content moderator",
        "D": "Review the text and flag inappropriate content",
        "C": ["Flag violence", "Flag hate speech", "Flag any mention of weapons"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a content moderator",
        "D": "Review the text and flag inappropriate content",
        "C": ["Flag violence"],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E5"], ["E6"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "C" in (result.conflict_components or [])


def test_case_19_transitive_o_e_cascade_x8_fails():
    """Test 19 — SEMANTIC_CONFLICT: O (E11) + E (E7), X8 fails (O requires enum, examples free-text)."""
    base = {
        "R": "You are a data analyst",
        "D": "Analyze the dataset and explain your findings",
        "C": [],
        "E": [{"input": "sales_data.csv", "output": "Revenue increased by 20% in Q3. This is because..."}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a data analyst",
        "D": "Analyze the dataset and explain your findings",
        "C": [],
        "E": base["E"],
        "O": {
            "type": "object",
            "properties": {"result": {"type": "string", "enum": ["increase", "decrease", "stable"]}},
            "required": ["result"],
        },
    }
    branch_b = {
        "R": "You are a data analyst",
        "D": "Analyze the dataset and explain your findings",
        "C": [],
        "E": [
            {"input": "sales_data.csv", "output": "Revenue increased by 20% in Q3. This is because..."},
            {"input": "customer_data.csv", "output": "Customer retention improved. The main driver was..."},
        ],
        "O": base["O"],
    }
    result = merge(base, branch_a, branch_b, ["E11"], ["E7"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X8"


def test_case_20_auto_merge_b_empty_operators():
    """Test 20 — AUTO_MERGE: branch_B has no operators, merged = A for R, base for rest."""
    base = {
        "R": "You are a recipe assistant",
        "D": "Suggest a recipe based on the ingredients",
        "C": ["Use only provided ingredients"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are an expert chef and recipe assistant",
        "D": "Suggest a recipe based on the ingredients",
        "C": ["Use only provided ingredients"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = dict(base)
    result = merge(base, branch_a, branch_b, ["E12"], [], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert result.merged_prompt["R"] == "You are an expert chef and recipe assistant"


def test_case_21_semantic_conflict_x8_fails_plain_string_vs_object():
    """Test 21 — SEMANTIC_CONFLICT: O (E11) + E (E8), X8 fails (example outputs plain strings, O expects object)."""
    base = {
        "R": "You are a sentiment classifier",
        "D": "Classify the sentiment",
        "C": [],
        "E": [{"input": "I love this", "output": "positive"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a sentiment classifier",
        "D": "Classify the sentiment",
        "C": [],
        "E": base["E"],
        "O": {
            "type": "object",
            "properties": {"label": {"type": "string"}, "score": {"type": "number", "minimum": 0, "maximum": 1}},
            "required": ["label", "score"],
        },
    }
    branch_b = {
        "R": "You are a sentiment classifier",
        "D": "Classify the sentiment",
        "C": [],
        "E": [
            {"input": "I love this", "output": "positive"},
            {"input": "This is terrible", "output": "negative"},
        ],
        "O": base["O"],
    }
    result = merge(base, branch_a, branch_b, ["E11"], ["E8"], None)
    assert result.status == "SEMANTIC_CONFLICT"
    assert result.failed_check == "X8"


def test_case_22_structural_conflict_same_component_c_both_add():
    """Test 22 — STRUCTURAL_CONFLICT: both branches modified C (E4 and E4)."""
    base = {
        "R": "You are a legal document reviewer",
        "D": "Review the contract clause",
        "C": ["Be objective"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a legal document reviewer",
        "D": "Review the contract clause",
        "C": ["Be objective", "Cite relevant law when applicable"],
        "E": [],
        "O": {"type": "free"},
    }
    branch_b = {
        "R": "You are a legal document reviewer",
        "D": "Review the contract clause",
        "C": ["Be objective", "Flag any ambiguous language"],
        "E": [],
        "O": {"type": "free"},
    }
    result = merge(base, branch_a, branch_b, ["E4"], ["E4"], None)
    assert result.status == "STRUCTURAL_CONFLICT"
    assert "C" in (result.conflict_components or [])


def test_case_24_auto_merge_r_vs_o_no_r_edges():
    """Test 24 — AUTO_MERGE: R + O disjoint touches; R has no graph edges → no cross validators."""
    base = {
        "R": "You are a helpful assistant",
        "D": "Answer the question",
        "C": [],
        "E": [{"input": "What is 2+2?", "output": "4"}],
        "O": {"type": "free"},
    }
    branch_a = {
        "R": "You are a precise and factual assistant",
        "D": "Answer the question",
        "C": [],
        "E": base["E"],
        "O": base["O"],
    }
    branch_b = {
        "R": "You are a helpful assistant",
        "D": "Answer the question",
        "C": [],
        "E": base["E"],
        "O": {"type": "object", "properties": {"answer": {"type": "string"}}, "required": ["answer"]},
    }
    result = merge(base, branch_a, branch_b, ["E13"], ["E11"], None)
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None


def test_case_25_auto_merge_all_validators_pass():
    """Test 25 — AUTO_MERGE: D (E2) + E (E7), X4/X8/X7 pass (geography, JSON examples conform)."""
    base = {
        "R": "You are a geography tutor",
        "D": "Name the capital city of the given country",
        "C": ["Answer in one word only"],
        "E": [{"input": "France", "output": "Paris"}],
        "O": {"type": "object", "properties": {"capital": {"type": "string"}}, "required": ["capital"]},
    }
    branch_a = {
        "R": "You are a geography tutor",
        "D": "Identify and name the capital city of the given country",
        "C": ["Answer in one word only"],
        "E": base["E"],
        "O": base["O"],
    }
    branch_b = {
        "R": "You are a geography tutor",
        "D": "Name the capital city of the given country",
        "C": ["Answer in one word only"],
        "E": [
            {"input": "France", "output": '{"capital": "Paris"}'},
            {"input": "Germany", "output": '{"capital": "Berlin"}'},
            {"input": "Japan", "output": '{"capital": "Tokyo"}'},
        ],
        "O": base["O"],
    }
    result = merge(base, branch_a, branch_b, ["E2"], ["E7"], MergeConfig(x4_similarity_drop_threshold=0.35))
    assert result.status == "AUTO_MERGE"
    assert result.merged_prompt is not None
    assert len(result.merged_prompt["E"]) == 3
