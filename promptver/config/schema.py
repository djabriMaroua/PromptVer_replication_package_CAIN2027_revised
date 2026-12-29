"""Prompt YAML schema definitions.

Prompt = { P (template), H (hyperparameters), M (model snapshot), C (context schema), T (test set), metrics }

The prompt template P decomposes into:
  R (Role): Persona assigned to the model (e.g. 'expert linguist')
  D (Directive): Core task instruction (what to do)
  Ctx (Context): Injected external knowledge (RAG, documents, background) — not rules
  C (Constraints): Rules and limitations (what NOT to do)
  E (Examples): Few-shot demonstrations for the task
  O (Output Schema): Format requirements (JSON, bullets, etc.)

YAML keys: role/system (R), directive/instruction (D), context (Ctx / knowledge), constraints (C),
examples (E), output_schema (O), hyperparameters (H), model_snapshot (M),
context_schema (schema for variables/inputs at prompt level), test_set (T), metrics.
"""

# Prompt-level and template component keys
COMPONENT_KEYS = [
    "id",
    "name",
    "description",
    # Template P: R, D, C, E, O
    "system",           # R (Role) — alias: role
    "instruction",      # D (Directive) — alias: directive
    "context",          # Ctx — injected knowledge / background (not constraints)
    "constraints",    # C — rules and limitations
    "examples",        # E (Examples)
    "output_schema",    # O (Output Schema)
    "hyperparameters",  # H
    "model_snapshot",   # M
    "context_schema",   # C at prompt level (schema for context)
    "test_set",        # T
    "metrics",         # map of (metric name -> value)
    "metadata",
]

COMPONENTS = COMPONENT_KEYS

# Minimum: at least R (role/system) or D (directive/instruction) must be present
REQUIRED_COMPONENTS = ["id", "name"]
REQUIRED_ROLE_OR_DIRECTIVE = ["system", "instruction"]

# Model snapshot pattern: e.g. gpt-4-0613, claude-3-opus-20240229
MODEL_SNAPSHOT_PATTERN = r"^[a-z0-9][a-z0-9-]*(?:/\w+)?(?:-\d{4}(?:-\d{2})?(?:-\d{2})?)?$"

# Hyperparameter ranges (optional validation)
HYPERPARAMETER_RANGES = {
    "temperature": (0.0, 2.0),
    "top_p": (0.0, 1.0),
    "top_k": (1, 100),
    "presence_penalty": (-2.0, 2.0),
    "frequency_penalty": (-2.0, 2.0),
}

# JSON Schema / validation rules
PROMPT_SCHEMA = {
    "type": "object",
    "properties": {
        **{
            c: {"type": "string"}
            for c in (
                "id",
                "name",
                "description",
                "system",
                "instruction",
                "context",
                "constraints",
                "examples",
            )
        },
        "output_schema": {"type": ["object", "string"]},
        "hyperparameters": {"type": "object"},
        "model_snapshot": {"type": "string"},
        "context_schema": {"type": ["object", "string"]},
        "test_set": {"type": "array"},
        "metrics": {"type": "object"},
        "metadata": {"type": "object"},
    },
    "required": REQUIRED_COMPONENTS,
}
