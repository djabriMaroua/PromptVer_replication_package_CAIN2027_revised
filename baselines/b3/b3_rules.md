# B3_STRUCTURAL_CHECKER_v1

Frozen before evaluation.


B3 STRUCTURAL_CHECKER rules (deterministic):

MAJOR evidence (any triggers MAJOR):
M1. Template variables: required placeholder set removed/renamed/added incompatibly
    ({{var}} / {var} / <VAR> patterns extracted from rendered+structured text).
M2. Output schema JSON: required property removed/renamed; incompatible required type;
    additionalProperties tightened from true→false with new required exclusions;
    required array items removed.
M3. Output schema / format string: parser-visible format change text↔json/yaml/xml
    when both sides declare a format.
M4. Label-space: explicit allowed label enumeration shrinks or renames labels
    (detected from constraints/directive lines listing labels).
M5. Required output field named in directive/constraints removed in NEW.

MINOR evidence (only if no MAJOR):
N1. Output schema: optional property added; required set unchanged; types compatible.
N2. Label-space: compatible extension (new labels added; old labels retained).
N3. Explicit optional extension language in constraints without removing old contract.

Otherwise PATCH.

