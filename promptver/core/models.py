"""All Pydantic data models."""

from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


# Prompt = { P (template), H, M, Ctx (context_schema), T, metrics }
# Template P = R (Role), D (Directive), Ctx (injected context), C (Constraints), E, O

class ModelCapabilities(BaseModel):
    """Capability flags for model tier τ(M); prefer over bare model name."""

    zero_shot: bool = False
    cot: bool = False  # chain-of-thought
    instruction_following: bool = False


class ModelSnapshotInfo(BaseModel):
    """Structured model identity for μ(ΔM) and tier (used by SemVer-style label)."""

    family: str = ""
    version: str = ""
    capabilities: ModelCapabilities = Field(default_factory=ModelCapabilities)
    raw_snapshot: str = ""


class PromptDocument(BaseModel):
    """Parsed prompt YAML document. Prompt = {P, H, M, Ctx, T} + metrics; P = R, D, Ctx, C, E, O."""

    id: str = ""
    name: str = ""
    description: Optional[str] = None
    # P (template)
    system: str = ""  # R (Role)
    instruction: Optional[str] = None  # D (Directive)
    context: Optional[str] = None  # Ctx — injected external knowledge (RAG, pasted docs, background)
    constraints: Optional[str] = None  # C — rules/limitations (e.g. do not use external libraries)
    examples: Optional[str] = None  # E (Examples)
    output_schema: Optional[dict[str, Any] | str] = None  # O (Output Schema)
    # H, M, C (prompt-level), T
    hyperparameters: Optional[dict[str, Any]] = None  # H
    model_snapshot: Optional[str] = None  # M
    context_schema: Optional[dict[str, Any] | str] = None  # C (context schema at prompt level)
    test_set: Optional[list[dict[str, Any]]] = None  # T
    metrics: Optional[dict[str, Any]] = None  # map of (metric name -> value)
    metadata: Optional[dict[str, Any]] = None
    line_number: Optional[int] = Field(default=None, exclude=True)


class VersionNode(BaseModel):
    """A node in the version graph."""

    commit_sha: str
    prompt_id: str
    parent_shas: list[str] = Field(default_factory=list)
    metadata: Optional[dict[str, Any]] = None


class DiffResult(BaseModel):
    """Result of a semantic diff between two prompt versions."""

    prompt_id: str
    old_version: Optional[str] = None
    new_version: Optional[str] = None
    operators: list[str] = Field(default_factory=list)
    distance: float = 0.0
    risk_score: float = 0.0
    version_label: Optional[str] = Field(
        default=None,
        description="SemVer-style label: patch, minor, or major (operators + ΔM).",
    )
    details: Optional[dict[str, Any]] = None


class RiskResult(BaseModel):
    """Risk assessment for a set of changes."""

    overall_score: float = 0.0
    level: str = "low"  # low, medium, high
    explanations: list[str] = Field(default_factory=list)
    by_file: dict[str, float] = Field(default_factory=dict)


# --- Module 3: Semantic Engine ---

# Component keys used for diff (exclude id, name, metadata for granular diff)
DIFF_COMPONENT_KEYS = [
    "system",
    "instruction",
    "context",
    "constraints",
    "examples",
    "output_schema",
    "hyperparameters",
    "model_snapshot",
    "context_schema",
    "test_set",
    "metrics",
]


class ComponentChangeItem(BaseModel):
    """One component's before/after state and change flags (Layer 1)."""

    component: str
    before_text: Optional[str] = None
    after_text: Optional[str] = None
    changed: bool = False
    formatting_only: bool = False  # True if only whitespace/ordering changed


class ComponentChanges(BaseModel):
    """Structured result of component-wise comparison between two PromptDocuments."""

    prompt_id: str = ""
    items: list[ComponentChangeItem] = Field(default_factory=list)
    changed_component_names: list[str] = Field(default_factory=list)
    has_semantic_change: bool = False  # At least one non-formatting change


class DetectedOperator(BaseModel):
    """A detected E1-E20 operator with confidence score."""

    code: str
    confidence: float = 1.0
    component: Optional[str] = None  # Which component triggered it
    is_rephrase: bool = False  # True if same meaning (e.g. Role rephrase) — no meaning shift
    rationale: Optional[str] = None  # Unified classifier explanation (optional)


class RiskFeatures(BaseModel):
    """Feature vector for risk model (pages 26-30)."""

    # Component distances (per-component embedding and NLI distances)
    d_emb_role: float = 0.0
    d_emb_directive: float = 0.0
    d_emb_constraints: float = 0.0
    d_emb_examples: float = 0.0
    d_emb_output_schema: float = 0.0
    d_nli_role: float = 0.0
    d_nli_directive: float = 0.0
    d_nli_constraints: float = 0.0
    d_nli_examples: float = 0.0
    d_nli_output_schema: float = 0.0
    # Operator one-hot (E1-E20 present or not)
    operator_codes: list[str] = Field(default_factory=list)
    # Deployment / context
    deployment_model: str = ""  # e.g. gpt-4o, claude-3
    baseline_quality: float = 0.0  # Previous performance score
    edit_depth: int = 1  # 1, 2, 3+
    task_type: str = ""  # NLI, IE, CLS, other
    # Optional interaction terms (can be computed in model)
    deployment_gpt4o: float = 0.0  # 1.0 if model is gpt-4o
    deployment_claude: float = 0.0  # 1.0 if claude

    model_config = ConfigDict(extra="allow")  # Allow interaction terms etc.


# --- Consistency checks (R↔D, C↔C, etc.) ---


class ConsistencyIssue(BaseModel):
    """A single consistency check result: pass, fail, or skipped."""

    case: str  # e.g. "Contradictory constraints", "Role ↔ Directive"
    components: str  # e.g. "C ↔ C", "R ↔ D"
    detection_method: str  # e.g. "Antonym lexicon + numeric interval + negation pattern"
    passed: bool  # True if consistent
    message: str = ""  # Human-readable detail
    details: Optional[dict[str, Any]] = None
    severity: str = "block"  # "block" | "warn" — block fails commit; warn is advisory


class ConsistencyResult(BaseModel):
    """Result of running all consistency checks on a prompt document."""

    prompt_id: str = ""
    issues: list[ConsistencyIssue] = Field(default_factory=list)
    all_passed: bool = True  # True iff every issue has passed=True
    blocks: list[ConsistencyIssue] = Field(default_factory=list)  # issues with passed=False and severity=block
