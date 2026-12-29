# CLI Reference

Entry point: `pv` (or `python -m interfaces.cli.main`).

## Commands

| Command | Description |
|---------|-------------|
| `pv init` | Initialize repo for prompt versioning |
| `pv status` | Show status and risk preview |
| `pv diff` | Semantic diff (Layer 1–3) |
| `pv history` | Version graph |
| `pv commit` | Commit with validation |
| `pv merge` | Semantic merge |
| `pv test` | Run targeted tests |
| `pv config` | Get/set config |
| `pv serve` | Launch web dashboard |
| `pv install-hooks` | Install Git hooks |
| `pv version` | Tool version |

## Global options

- `--repo`, `-r`: Repository path (default: current directory)
- `--verbose`, `-v`: Verbose output
