"""Custom exception hierarchy."""


class PromptVersioningError(Exception):
    """Base exception for prompt-versioning-tool."""

    pass


class ValidationError(PromptVersioningError):
    """Schema or business rule validation failed."""

    pass


class GitError(PromptVersioningError):
    """Git operation failed."""

    pass


class ParseError(PromptVersioningError):
    """YAML or prompt parsing failed."""

    pass


class StorageError(PromptVersioningError):
    """Version graph storage (e.g. Git Notes) failed."""

    pass
