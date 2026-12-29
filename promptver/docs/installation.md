# Installation

## Requirements

- Python 3.10+
- Git

## From source

```bash
git clone <repo>
cd prompt-versioning-tool
pip install -e .
```

## Optional: Redis

For embedding cache: set `REDIS_URL` or use local Redis.

## Optional: PostgreSQL

For web dashboard persistence: set `DATABASE_URL`.
