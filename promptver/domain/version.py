"""Version entity."""

from dataclasses import dataclass
from typing import List


@dataclass
class Version:
    commit_sha: str
    prompt_id: str
    parent_shas: List[str]
