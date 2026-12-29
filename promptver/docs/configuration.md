# Configuration

## Repository config

Create `.prompt-version.toml` in your repo (or run `pv init`):

```toml
[prompt-version]
prompts_dir = "prompts"
git_notes_ref = "refs/notes/prompt-version"
```

## Environment variables

| Variable | Description |
|----------|-------------|
| `PV_PROMPTS_DIR` | Directory for prompt YAML files |
| `PV_LOG_LEVEL` | Logging level (default: INFO) |
| `PV_EMBEDDING_MODEL` | Sentence embedding model name |
| `PV_RISK_MODEL_PATH` | Path to risk model weights |
| `REDIS_URL` | Redis URL for cache |
| `DATABASE_URL` | Database for web app |
