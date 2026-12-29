"""Module 2: YAML Parser – parse, validate, normalize, canonicalize prompt YAML into structured objects."""

from core.models import PromptDocument

from modules.module2_yaml_parser.parser import (
    parse_prompt_file,
    parse_prompt_file_multi,
    parse_yaml_string,
    parse_yaml_string_multi,
)
from modules.module2_yaml_parser.components import (
    extract_components,
    extract_role,
    extract_directive,
    extract_constraints,
    extract_examples,
    extract_output_schema,
    extract_hyperparameters,
    extract_model_snapshot,
    extract_test_set,
)
from modules.module2_yaml_parser.normalizer import (
    normalize_text,
    normalize_line_endings,
    normalize_unicode,
    normalize_for_comparison,
    remove_comments_for_comparison,
    sort_list_canonical,
    normalize_document_for_comparison,
)
from modules.module2_yaml_parser.validator import validate
from modules.module2_yaml_parser.canonicalizer import (
    canonical_hash,
    canonical_hash_cached,
    clear_canonical_cache,
)
from modules.module2_yaml_parser.loader import (
    find_prompt_files,
    load_prompt_files,
    load_prompt_file_with_includes,
    watch_prompt_files,
)
from modules.module2_yaml_parser.serializer import to_yaml, to_yaml_block, to_yaml_flow

__all__ = [
    "PromptDocument",
    "parse_prompt_file",
    "parse_prompt_file_multi",
    "parse_yaml_string",
    "parse_yaml_string_multi",
    "extract_components",
    "extract_role",
    "extract_directive",
    "extract_constraints",
    "extract_examples",
    "extract_output_schema",
    "extract_hyperparameters",
    "extract_model_snapshot",
    "extract_test_set",
    "normalize_text",
    "normalize_line_endings",
    "normalize_unicode",
    "normalize_for_comparison",
    "remove_comments_for_comparison",
    "sort_list_canonical",
    "normalize_document_for_comparison",
    "validate",
    "canonical_hash",
    "canonical_hash_cached",
    "clear_canonical_cache",
    "find_prompt_files",
    "load_prompt_files",
    "load_prompt_file_with_includes",
    "watch_prompt_files",
    "to_yaml",
    "to_yaml_block",
    "to_yaml_flow",
]
