"""CLI entry point and command registration."""

import logging
import os
import warnings

# Quieter Hugging Face / transformers when commands load embedding & NLI models
# (diff/risk/commit path). Set in the environment to override.
# HF_HUB_VERBOSITY must be set before huggingface_hub is imported (silences X-HF-Warning / unauthenticated Hub).
os.environ.setdefault("HF_HUB_VERBOSITY", "error")
os.environ.setdefault("TRANSFORMERS_VERBOSITY", "error")
os.environ.setdefault("HF_HUB_DISABLE_PROGRESS_BARS", "1")
os.environ.setdefault("TOKENIZERS_PARALLELISM", "false")

# Hide noisy stderr from optional GPU stack (WSL / old drivers — CPU path still works).
warnings.filterwarnings("ignore", message=r".*CUDA initialization:.*", category=UserWarning)
warnings.filterwarnings("ignore", message=r".*NVIDIA driver on your system is too old.*", category=UserWarning)
try:
    warnings.filterwarnings("ignore", category=UserWarning, module=r"torch\.cuda")
except Exception:
    pass
for _log in (
    "huggingface_hub",
    "huggingface_hub.utils._http",
    "transformers",
    "sentence_transformers",
    "torch",
):
    logging.getLogger(_log).setLevel(logging.ERROR)

from pathlib import Path
from typing import Optional

import typer

from interfaces.cli.context import CliContext

app = typer.Typer(
    name="pv",
    help="Prompt Versioning Tool: version, diff, and manage LLM prompts.",
    add_completion=False,
)


def get_context(
    ctx: typer.Context,
    repo: Optional[Path] = typer.Option(None, "--repo", "-r", help="Repository path"),
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
) -> CliContext:
    return CliContext(repo_path=repo or Path.cwd(), verbose=verbose)


# Register command modules
from interfaces.cli.commands import (
    init,
    status,
    diff,
    analyze_staged,
    history,
    note as note_cmd,
    commit,
    merge,
    test,
    config as config_cmd,
    serve,
    install_hooks,
    version as version_cmd,
    consistency,
    rollback,
    ui as ui_cmd,
    promptver as promptver_cmd,
)

if init is not None:
    app.command("init")(init.cmd)
if status is not None:
    app.command("status")(status.cmd)
if diff is not None:
    app.command("diff")(diff.cmd)
if analyze_staged is not None:
    app.command("analyze-staged")(analyze_staged.cmd)
if consistency is not None:
    app.command("consistency")(consistency.cmd)
if rollback is not None:
    app.command("rollback")(rollback.cmd)
if ui_cmd is not None:
    app.command("ui")(ui_cmd.cmd)
if history is not None:
    app.command("history")(history.cmd)
    app.command("log")(history.cmd)
if note_cmd is not None:
    app.command("note")(note_cmd.cmd)
if commit is not None:
    app.command("commit")(commit.cmd)
if merge is not None:
    app.command("merge")(merge.cmd)
if test is not None:
    app.command("test")(test.cmd)
if config_cmd is not None:
    app.command("config")(config_cmd.cmd)
if serve is not None:
    app.command("serve")(serve.cmd)
if install_hooks is not None:
    app.add_typer(install_hooks.hooks_app, name="hooks")
    app.command("install-hooks")(install_hooks.cmd)
if version_cmd is not None:
    app.command("version")(version_cmd.cmd)
if promptver_cmd is not None:
    app.add_typer(promptver_cmd.app, name="promptver")


if __name__ == "__main__":
    app()
