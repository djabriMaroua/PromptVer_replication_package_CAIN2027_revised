"""Individual CLI commands.

Commands that need the semantic engine are skipped when that package is absent.
`pv promptver check` does not use it.
"""

import importlib


def _load(name):
    try:
        return importlib.import_module(f"interfaces.cli.commands.{name}")
    except ImportError:
        return None


init = _load("init")
status = _load("status")
diff = _load("diff")
analyze_staged = _load("analyze_staged")
history = _load("history")
note = _load("note")
commit = _load("commit")
merge = _load("merge")
test = _load("test")
config = _load("config")
serve = _load("serve")
install_hooks = _load("install_hooks")
version = _load("version")
consistency = _load("consistency")
rollback = _load("rollback")
ui = _load("ui")
promptver = _load("promptver")

__all__ = [
    "init",
    "status",
    "diff",
    "analyze_staged",
    "history",
    "note",
    "commit",
    "merge",
    "test",
    "config",
    "serve",
    "install_hooks",
    "version",
    "consistency",
    "rollback",
    "ui",
    "promptver",
]
