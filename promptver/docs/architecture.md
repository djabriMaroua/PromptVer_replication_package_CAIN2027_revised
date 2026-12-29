# Architecture

## Layers

1. **Interfaces**: CLI (Typer), Git hooks, Web (FastAPI)
2. **Services**: Commit, diff, risk, test, merge, notification, cache
3. **Modules**:
   - Module 1: Git interface (detector, retriever, commit, branch, merge, notes)
   - Module 2: YAML parser (parser, components, validator, canonicalizer, loader, serializer)
   - Module 3: Semantic engine (differ, operator detection, distance, risk model, layers 1–3)
   - Module 4: Version graph (graph, storage, cache, queries, merge strategy, lineage, exporters)
4. **ML**: Embeddings, NLI, tokenizer, cache, risk model
5. **Domain**: Prompt, Version, Change, Risk, events
6. **Infrastructure**: Database, Redis, LLM client, test runner, CI, email

## Data flow

- **Commit**: changed files (detector) → parse → diff → risk → block or commit → post-commit notes
- **Diff**: Git retriever + parser → semantic engine → DiffResult
- **Version graph**: Stored in Git Notes; loaded/cached for history and merge
