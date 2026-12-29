"""ASCII tree rendering."""

from rich.tree import Tree
from rich.console import Console

console = Console()


def render_tree(root_label: str, children: list[tuple[str, list]] | None = None) -> Tree:
    """Build a Rich Tree. children: list of (label, sub_children)."""
    tree = Tree(root_label)
    if children:
        for label, sub in children:
            branch = tree.add(label)
            for s in sub:
                branch.add(str(s))
    return tree
