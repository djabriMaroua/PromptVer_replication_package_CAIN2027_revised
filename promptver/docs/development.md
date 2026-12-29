# Development

## Setup

```bash
pip install -e ".[dev]"
make install-dev
```

## Tests

```bash
pytest tests/ -v
make test-cov
```

## Hooks

```bash
pv install-hooks
```

## Web

```bash
pv serve
# or
python scripts/launch_web.py
```

## Scripts

- `scripts/train_model.py` — Train risk model
- `scripts/generate_dataset.py` — Generate training data
- `scripts/benchmark.py` — Performance benchmarks
- `scripts/cleanup.py` — Clear caches
