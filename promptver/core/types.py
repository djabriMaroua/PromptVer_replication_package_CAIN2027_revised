"""Type aliases, enums, and protocols."""

from typing import Protocol, runtime_checkable

# Type aliases
RepoPath = str
CommitSha = str
PromptId = str


class PromptLike(Protocol):
    """Protocol for prompt-like objects (e.g. parsed YAML)."""

    @property
    def id(self) -> str: ...
    @property
    def system(self) -> str: ...


@runtime_checkable
class StorageBackend(Protocol):
    """Protocol for version graph storage (e.g. Git Notes)."""

    def read(self, ref: str) -> bytes: ...
    def write(self, ref: str, data: bytes) -> None: ...
