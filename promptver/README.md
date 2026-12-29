# Prompt Versioning Tool

A tool for versioning, diffing, and managing LLM prompts with semantic analysis, risk prediction, and Git integration.

## Features

- **Prompt YAML schema**: 8-component structured prompts with validation
- **Semantic diff**: Layer 1–3 analysis with E1–E20 operator detection
- **Risk model**: Predict impact of prompt changes before commit
- **Version graph**: Stored in Git Notes; lineage and merge strategies
- **CLI & Web**: Command-line interface and FastAPI dashboard
- **Git hooks**: Pre-commit validation, prepare-commit-msg, post-commit, pre-push, post-merge, pre-rebase

## Installation

```bash
# From source
pip install -e .

# Or with uv
uv pip install -e .
```

## Quick Start

```bash
# Initialize a prompt-versioned repository
pv init

# Check status and risk preview
pv status

# Semantic diff (working tree vs last commit)
pv diff

# Commit with validation
pv commit -m "Update system prompt"

# Launch web dashboard
pv serve
```

## Configuration

- **CLI config**: `.prompt-version.toml` in repo root (see `examples/.prompt-version.toml`)
- **Environment**: See `config/settings.py` and `docs/configuration.md`

## Documentation

- [Installation](docs/installation.md)
- [Configuration](docs/configuration.md)
- [CLI Reference](docs/cli_reference.md)
- [Web Dashboard](docs/web_dashboard.md)
- [Architecture](docs/architecture.md)
- [API Reference](docs/api_reference.md)
- [Contributing](docs/contributing.md)
- [Development](docs/development.md)

## License

See [LICENSE](LICENSE).
