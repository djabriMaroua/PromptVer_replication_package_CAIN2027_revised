"""Git interface: abstract Git operations, version retrieval, change detection."""

from modules.module1_git_interface.detector import (
    FileChange,
    detect_changed_prompt_files,
    detect_merge_conflicts_in_prompts,
)
from modules.module1_git_interface.retriever import (
    RetrievalMetadata,
    retrieve_file_content,
    retrieve_file_content_with_metadata,
    retrieve_from_parent_commit,
)
from modules.module1_git_interface.rollback import (
    RollbackError,
    RollbackResult,
    resolve_prompt_relative_path,
    rollback_prompt_to_commit,
)
from modules.module1_git_interface.git_utils import (
    get_repo_root,
    get_current_branch,
    list_all_branches,
    get_commit_history_for_file,
    is_repo_clean,
    get_merge_base,
    validate_commit_sha,
)
from modules.module1_git_interface.commit import (
    validate_commit_message,
    create_commit,
    attach_notes_to_commit,
    amend_commit_with_metadata,
)
from modules.module1_git_interface.branch import (
    create_branch,
    list_branches,
    list_branches_with_prompt_version_info,
    delete_branch,
    get_branch_divergence,
)
from modules.module1_git_interface.merge import (
    merge_branch,
    get_merge_conflict_details,
    detect_merge_conflicts_in_prompt_files,
    abort_merge,
    abort_merge_on_semantic_conflicts,
)
from modules.module1_git_interface.notes import (
    PromptNote,
    iter_notes,
    read_notes,
    read_notes_json,
    write_notes,
    write_notes_json,
    list_notes,
    delete_notes,
)

__all__ = [
    # detector
    "FileChange",
    "detect_changed_prompt_files",
    "detect_merge_conflicts_in_prompts",
    # retriever
    "RetrievalMetadata",
    "retrieve_file_content",
    "retrieve_file_content_with_metadata",
    "retrieve_from_parent_commit",
    # rollback
    "RollbackError",
    "RollbackResult",
    "resolve_prompt_relative_path",
    "rollback_prompt_to_commit",
    # git_utils
    "get_repo_root",
    "get_current_branch",
    "list_all_branches",
    "get_commit_history_for_file",
    "is_repo_clean",
    "get_merge_base",
    "validate_commit_sha",
    # commit
    "validate_commit_message",
    "create_commit",
    "attach_notes_to_commit",
    "amend_commit_with_metadata",
    # branch
    "create_branch",
    "list_branches",
    "list_branches_with_prompt_version_info",
    "delete_branch",
    "get_branch_divergence",
    # merge
    "merge_branch",
    "get_merge_conflict_details",
    "detect_merge_conflicts_in_prompt_files",
    "abort_merge",
    "abort_merge_on_semantic_conflicts",
    # notes
    "PromptNote",
    "iter_notes",
    "read_notes",
    "read_notes_json",
    "write_notes",
    "write_notes_json",
    "list_notes",
    "delete_notes",
]
