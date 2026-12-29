"""Main entry point for YAML parsing. Parse, validate, and produce PromptObject (PromptDocument)."""

from pathlib import Path
from typing import Optional

import yaml
from yaml.loader import SafeLoader

from core.models import PromptDocument
from core.exceptions import ParseError
from modules.module2_yaml_parser.components import extract_components


class _LineLoader(SafeLoader):
    """YAML loader that preserves line number on the root mapping (for error reporting)."""

    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if hasattr(node, "start_mark"):
            mapping["__line__"] = node.start_mark.line + 1
        return mapping


def _raw_load_all(stream) -> list:
    """Load all YAML documents; resolve anchors and aliases (default SafeLoader behavior)."""
    return list(yaml.load_all(stream, Loader=_LineLoader))


def _data_to_document(data: dict) -> PromptDocument:
    """Convert raw dict (with optional __line__) to PromptDocument using component extraction."""
    line_number = data.pop("__line__", None)
    components = extract_components(data)
    if line_number is not None:
        components["line_number"] = line_number
    return PromptDocument(**components)


def load_yaml_to_raw_dict(content: str) -> dict:
    """Load YAML string to raw dict (first document only). Preserves include/merge and __line__."""
    try:
        docs = _raw_load_all(content)
    except yaml.YAMLError as e:
        raise ParseError(f"Invalid YAML: {e}") from e
    if not docs:
        raise ParseError("Empty YAML content")
    doc = docs[0]
    if not isinstance(doc, dict):
        raise ParseError("Expected a single YAML mapping (object), got something else")
    return dict(doc)


def parse_yaml_string(content: str) -> PromptDocument:
    """Parse YAML string to a single PromptDocument. Handles anchors and aliases.

    Raises:
        ParseError: If content is invalid or not a single document.
    """
    try:
        docs = _raw_load_all(content)
    except yaml.YAMLError as e:
        raise ParseError(f"Invalid YAML: {e}") from e
    if not docs:
        raise ParseError("Empty YAML content")
    if len(docs) > 1:
        # Use first document; caller can use parse_yaml_string_multi for all
        pass
    doc = docs[0]
    if not isinstance(doc, dict):
        raise ParseError("Expected a single YAML mapping (object), got something else")
    return _data_to_document(dict(doc))


def parse_yaml_string_multi(content: str) -> list[PromptDocument]:
    """Parse YAML string that may contain multiple documents. Returns list of PromptDocuments."""
    try:
        docs = _raw_load_all(content)
    except yaml.YAMLError as e:
        raise ParseError(f"Invalid YAML: {e}") from e
    result = []
    for d in docs:
        if not isinstance(d, dict):
            continue
        result.append(_data_to_document(dict(d)))
    return result


def parse_prompt_file(path: Path) -> PromptDocument:
    """Parse a prompt YAML file into a single PromptDocument. Error handling with path and location.

    Raises:
        ParseError: On read or parse failure, with message including path and optional line number.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as e:
        raise ParseError(f"Failed to read {path}: {e}") from e
    except UnicodeDecodeError as e:
        raise ParseError(f"Encoding error in {path}: {e}") from e
    try:
        doc = parse_yaml_string(text)
        return doc
    except ParseError as e:
        raise ParseError(f"Failed to parse {path}: {e}") from e


def parse_prompt_file_multi(path: Path) -> list[PromptDocument]:
    """Parse a prompt YAML file that may contain multiple documents."""
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        raise ParseError(f"Failed to read {path}: {e}") from e
    return parse_yaml_string_multi(text)
