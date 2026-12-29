"""Configuration (get/set/list)."""

from pathlib import Path
import typer
from rich.console import Console

console = Console()

CONFIG_FILE = ".prompt-version.toml"


def _load_config(repo: Path) -> dict:
    path = repo / CONFIG_FILE
    if not path.exists():
        return {}
    try:
        import tomllib
        return tomllib.loads(path.read_text())
    except Exception:
        try:
            import tomli as tomllib
            return tomllib.loads(path.read_text())
        except Exception:
            return {}


def _get_nested(data: dict, key: str):
    parts = key.split(".")
    for p in parts:
        data = data.get(p) if isinstance(data, dict) else None
        if data is None:
            return None
    return data


def cmd(
    repo: Path = typer.Option(Path.cwd(), "--repo", "-r"),
    get_key: str = typer.Argument(None, help="Get key (e.g. prompts_dir) or 'list'"),
    set_key: str = typer.Option(None, "--set", "-s", help="Set key (use key=value)"),
    list_all: bool = typer.Option(False, "--list", "-l", help="List all config"),
) -> None:
    """Get or set prompt-version config options. Use: config get <key> | config set key=value | config list."""
    repo = Path(repo)
    config_path = repo / CONFIG_FILE
    if list_all or (get_key and get_key.lower() == "list"):
        if not config_path.exists():
            console.print("[yellow]Not initialized. Run 'pv init' first.[/yellow]")
            raise typer.Exit(1)
        console.print(config_path.read_text())
        return
    if set_key:
        if "=" not in set_key:
            console.print("[red]Use key=value for --set[/red]")
            raise typer.Exit(1)
        k, v = set_key.split("=", 1)
        k = k.strip()
        v = v.strip().strip('"').strip("'")
        if not config_path.exists():
            config_path.write_text("[prompt-version]\n")
        text = config_path.read_text()
        if k in text:
            import re
            text = re.sub(rf"(\s*{re.escape(k)}\s*=\s*)[^\n]+", rf"\g<1>\"{v}\"", text)
        else:
            text = text.rstrip() + f"\n{k} = \"{v}\"\n"
        config_path.write_text(text)
        console.print(f"[green]Set {k} = {v}[/green]")
        return
    if get_key:
        data = _load_config(repo)
        if not data:
            console.print("[yellow]Not initialized.[/yellow]")
            raise typer.Exit(1)
        val = _get_nested(data, get_key)
        if val is None and "prompt-version" in data:
            val = _get_nested(data["prompt-version"], get_key)
        console.print(val if val is not None else "")
        return
    console.print("Use: [bold]pv config get <key>[/bold] | [bold]pv config set key=value[/bold] | [bold]pv config list[/bold]")
