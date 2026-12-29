"""System-wide constants."""

# Risk levels
RISK_LOW = "low"
RISK_MEDIUM = "medium"
RISK_HIGH = "high"

RISK_THRESHOLDS = {
    RISK_LOW: (0.0, 0.33),
    RISK_MEDIUM: (0.33, 0.66),
    RISK_HIGH: (0.66, 1.0),
}

# Diff layers (page 12)
LAYER_1 = "component"   # Component-level changes
LAYER_2 = "operator"    # E1-E20 operator detection
LAYER_3 = "semantic"    # Semantic distance / NLI

# Defaults
DEFAULT_ENCODING = "utf-8"
DEFAULT_YAML_EXT = (".yaml", ".yml")
