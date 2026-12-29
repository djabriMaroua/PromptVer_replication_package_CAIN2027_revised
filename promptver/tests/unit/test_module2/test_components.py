"""Unit tests for module2 YAML parser components (8-component extraction)."""

from modules.module2_yaml_parser.components import (
    extract_components,
    extract_constraints,
    extract_directive,
    extract_examples,
    extract_hyperparameters,
    extract_knowledge_context,
    extract_model_snapshot,
    extract_output_schema,
    extract_role,
    extract_test_set,
)


def test_extract_role_from_system():
    data = {"system": "You are a Python Expert."}
    assert extract_role(data) == "You are a Python Expert."


def test_extract_role_from_role_key():
    data = {"role": "You are an assistant."}
    assert extract_role(data) == "You are an assistant."


def test_extract_role_missing_returns_empty():
    data = {}
    assert extract_role(data) == ""


def test_extract_directive_from_instruction():
    data = {"instruction": "Refactor this code."}
    assert extract_directive(data) == "Refactor this code."


def test_extract_directive_missing_returns_none():
    data = {}
    assert extract_directive(data) is None


def test_extract_constraints_from_constraints_key():
    data = {"constraints": "Do not use eval."}
    assert extract_constraints(data) == "Do not use eval."


def test_extract_knowledge_context_from_context_key():
    data = {"context": "According to the report, sales rose in Q3."}
    assert extract_knowledge_context(data) == "According to the report, sales rose in Q3."


def test_extract_examples_string():
    data = {"examples": "User: Hi\nAssistant: Hello"}
    assert extract_examples(data) == "User: Hi\nAssistant: Hello"


def test_extract_examples_list_normalized_in_extract_components():
    data = {
        "id": "e",
        "name": "E",
        "examples": [
            {"input": "Q1", "output": "A1"},
            {"user": "Q2", "assistant": "A2"},
        ],
    }
    out = extract_components(data)
    assert "User: Q1\nAssistant: A1" in (out.get("examples") or "")
    assert "User: Q2\nAssistant: A2" in (out.get("examples") or "")


def test_extract_output_schema_dict():
    data = {"output_schema": {"type": "object", "properties": {"x": {"type": "string"}}}}
    assert extract_output_schema(data) == {"type": "object", "properties": {"x": {"type": "string"}}}


def test_extract_output_schema_regex_string():
    data = {"output_schema": "^\\d+$"}
    assert extract_output_schema(data) == "^\\d+$"


def test_extract_hyperparameters():
    data = {"hyperparameters": {"temperature": 0.7, "top_k": 40}}
    assert extract_hyperparameters(data) == {"temperature": 0.7, "top_k": 40}


def test_extract_hyperparameters_from_hyperparams_key():
    data = {"hyperparams": {"temperature": 0.5}}
    assert extract_hyperparameters(data) == {"temperature": 0.5}


def test_extract_model_snapshot():
    data = {"model_snapshot": "gpt-4-0613"}
    assert extract_model_snapshot(data) == "gpt-4-0613"


def test_extract_model_from_key():
    data = {"model": "claude-3-opus-20240229"}
    assert extract_model_snapshot(data) == "claude-3-opus-20240229"


def test_extract_test_set():
    data = {
        "test_set": [
            {"input": "in1", "output": "out1"},
            {"input": "in2", "output": "out2"},
        ]
    }
    assert extract_test_set(data) == [
        {"input": "in1", "output": "out1"},
        {"input": "in2", "output": "out2"},
    ]


def test_extract_components_full():
    data = {
        "id": "full",
        "name": "Full Prompt",
        "description": "A full example",
        "system": "You are R.",
        "instruction": "Do D.",
        "context": "Knowledge / RAG snippet here.",
        "constraints": "Do not cite external URLs.",
        "examples": "E here.",
        "output_schema": {"type": "object"},
        "hyperparameters": {"temperature": 0.8},
        "model_snapshot": "gpt-4",
        "test_set": [{"input": "i", "output": "o"}],
        "metadata": {"v": 1},
    }
    out = extract_components(data)
    assert out["id"] == "full"
    assert out["name"] == "Full Prompt"
    assert out["system"] == "You are R."
    assert out["instruction"] == "Do D."
    assert out["context"] == "Knowledge / RAG snippet here."
    assert out["constraints"] == "Do not cite external URLs."
    assert out["examples"] == "E here."
    assert out["output_schema"] == {"type": "object"}
    assert out["hyperparameters"] == {"temperature": 0.8}
    assert out["model_snapshot"] == "gpt-4"
    assert out["test_set"] == [{"input": "i", "output": "o"}]
    assert out["metadata"] == {"v": 1}


def test_extract_components_handles_missing_gracefully():
    data = {"id": "min", "name": "Min"}
    out = extract_components(data)
    assert out["id"] == "min"
    assert out["name"] == "Min"
    assert out["system"] == ""
    assert out.get("instruction") is None
    assert out.get("context") is None
    assert out.get("constraints") is None
    assert out.get("examples") is None
    assert out.get("output_schema") is None
    assert out.get("hyperparameters") is None
    assert out.get("model_snapshot") is None
    assert out.get("test_set") is None


def test_extract_directive_empty_string_returns_none():
    data = {"instruction": "   "}
    assert extract_directive(data) is None


def test_extract_constraints_empty_string_returns_none():
    data = {"constraints": ""}
    assert extract_constraints(data) is None


def test_extract_knowledge_context_empty_returns_none():
    data = {"context": ""}
    assert extract_knowledge_context(data) is None


def test_extract_examples_missing_returns_none():
    data = {}
    assert extract_examples(data) is None


def test_extract_output_schema_missing_returns_none():
    data = {}
    assert extract_output_schema(data) is None


def test_extract_hyperparameters_non_dict_returns_none():
    data = {"hyperparameters": "not a dict"}
    assert extract_hyperparameters(data) is None


def test_extract_model_snapshot_empty_string_returns_none():
    data = {"model_snapshot": "   "}
    assert extract_model_snapshot(data) is None


def test_extract_test_set_missing_returns_none():
    data = {}
    assert extract_test_set(data) is None


def test_extract_test_set_list_of_non_dict_normalized_to_input():
    data = {"test_set": ["a", "b"]}
    assert extract_test_set(data) == [{"input": "a"}, {"input": "b"}]


def test_extract_role_prefers_first_key_when_multiple_present():
    data = {"role": "Role.", "system": "System."}
    assert extract_role(data) == "Role."


def test_extract_directive_from_d_key():
    data = {"D": "Do it."}
    assert extract_directive(data) == "Do it."


def test_extract_examples_from_e_key():
    data = {"E": "Example."}
    assert extract_examples(data) == "Example."


def test_extract_output_schema_from_o_key():
    data = {"O": {"type": "string"}}
    assert extract_output_schema(data) == {"type": "string"}


def test_extract_hyperparameters_from_h_key():
    data = {"H": {"temperature": 0.5}}
    assert extract_hyperparameters(data) == {"temperature": 0.5}


def test_extract_model_snapshot_from_m_key():
    data = {"M": "gpt-4"}
    assert extract_model_snapshot(data) == "gpt-4"


def test_extract_test_set_from_tests_key():
    data = {"tests": [{"input": "x", "output": "y"}]}
    assert extract_test_set(data) == [{"input": "x", "output": "y"}]


def test_extract_components_filters_non_dict_metadata():
    data = {"id": "m", "name": "M", "metadata": ["not", "a", "dict"]}
    out = extract_components(data)
    assert out.get("metadata") is None


def test_extract_components_description_none_preserved():
    data = {"id": "d", "name": "D", "description": None}
    out = extract_components(data)
    assert "description" not in out or out["description"] is None
