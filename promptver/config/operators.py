"""E1-E20 atomic operator definitions for semantic diff (pages 15-16)."""

from typing import NamedTuple


class Operator(NamedTuple):
    code: str
    name: str
    description: str
    risk_weight: float


# E1-E20 operators per research spec (Edit ID, Edit Name, Change Type, Target, What Changes)
OPERATORS = [
    Operator("E1", "Instruction Addition", "Add a new explicit instruction (e.g., \"Explain your reasoning\", \"Answer in JSON\")", 0.5),
    Operator("E2", "Instruction Modification", "Change priority or meaning of an existing instruction", 0.6),
    Operator("E3", "Instruction Removal", "Remove an instruction entirely", 0.55),
    Operator("E4", "Constraint Addition", "Add a new constraint (e.g., \"Do not use external knowledge\")", 0.4),
    Operator("E5", "Constraint Tightening", "Make an existing constraint stricter or more specific", 0.45),
    Operator("E6", "Constraint Removal", "Remove a constraint", 0.35),
    Operator("E7", "Example Addition", "Add one or more examples", 0.25),
    Operator("E8", "Example Modification", "Change example content or labels", 0.4),
    Operator("E9", "Example Removal", "Remove examples entirely", 0.35),
    Operator("E10", "Output Format Addition", "Add explicit format requirements (JSON, bullets, table)", 0.35),
    Operator("E11", "Output Format Modification", "Change structure or strictness of output format", 0.45),
    Operator("E12", "Role Addition", "Add a role (e.g., \"You are an expert linguist\")", 0.4),
    Operator("E13", "Role Modification", "Change role description", 0.5),
    Operator("E14", "Role Removal", "Remove role entirely", 0.45),
    Operator("E15", "Rephrase Instruction", "Rewrite text without changing meaning (Directive/Constraints)", 0.15),
    Operator("E16", "Rephrase Examples", "Rewrite examples with same semantics", 0.2),
    Operator("E17", "Formatting Change", "Change whitespace, bullet points, ordering (Global Prompt Layout)", 0.05),
    Operator("E18", "Structural Reorder", "Reorder role / instruction / examples (Component Order)", 0.2),
    Operator("E19", "Generalization", "Replace concrete values with placeholders (Instruction/Variables)", 0.35),
    Operator("E20", "Error Correction", "Fix grammar, spelling, syntax (Any Text Component)", 0.1),
]

OPERATOR_BY_CODE = {op.code: op for op in OPERATORS}

# Change type for display (Addition | Modification | Removal | Rephrase | Formatting | Restructure | Generalization | Correction)
OPERATOR_CHANGE_TYPE = {
    "E1": "Addition", "E2": "Modification", "E3": "Removal",
    "E4": "Addition", "E5": "Modification", "E6": "Removal",
    "E7": "Addition", "E8": "Modification", "E9": "Removal",
    "E10": "Addition", "E11": "Modification",
    "E12": "Addition", "E13": "Modification", "E14": "Removal",
    "E15": "Rephrase", "E16": "Rephrase", "E17": "Formatting",
    "E18": "Restructure", "E19": "Generalization", "E20": "Correction",
}

# Map document component key -> human-readable "Target Prompt Component"
COMPONENT_DISPLAY_NAMES = {
    "id": "Prompt ID",
    "name": "Display name",
    "description": "Description",
    "system": "Role / Persona",
    "instruction": "Directive / Task Instruction",
    "context": "Context / Injected knowledge",
    "constraints": "Constraints / Rules",
    "examples": "Examples / Few-shot",
    "output_schema": "Output Schema / Format",
    "hyperparameters": "Hyperparameters",
    "model_snapshot": "Model Snapshot",
    "context_schema": "Context Schema",
    "test_set": "Test Set",
    "metrics": "Metrics",
    "metadata": "Metadata",
}
