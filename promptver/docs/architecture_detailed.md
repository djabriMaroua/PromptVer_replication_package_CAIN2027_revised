# Prompt Versioning Tool — Architecture (Global View)

## 1. What the system does

The tool **versions, diffs, and merges** LLM prompts: structured YAML (R, D, C, E, O, H, M, T), **semantic diff** with E1–E20 operators, **risk** before commit, **version graph** in Git Notes, and a **three-way merge** with dependency validators (X4, X5, X7, X8, C1). No LLM API is called in the core pipeline.

---

## 2. Global architecture

```
                    ┌─────────────────────────────────────────┐
                    │            INTERFACES                     │
                    │   CLI  ·  Git Hooks  ·  Web (FastAPI)     │
                    └─────────────────────┬───────────────────┘
                                          │
                    ┌─────────────────────▼───────────────────┐
                    │              DOMAIN                     │
                    │  Git  ·  YAML Parser  ·  Semantic Engine │
                    │       ·  Version Graph & Merge           │
                    └─────────────────────┬───────────────────┘
                                          │
          ┌───────────────────────────────┼───────────────────────────────┐
          ▼                               ▼                               ▼
   ┌──────────────┐              ┌──────────────┐              ┌──────────────┐
   │ Core / Config│              │      ML      │              │ Persistence  │
   │ (models,     │              │ (embeddings, │              │ Git + Notes  │
   │  schema,     │              │  NLI, risk)   │              │              │
   │  operators)  │              │              │              │              │
   └──────────────┘              └──────────────┘              └──────────────┘
```

- **Interfaces:** entry points (CLI, hooks, web).
- **Domain:** four logical areas — Git (detect, retrieve, commit, notes), YAML (parse, validate, load), Semantic Engine (diff, operators E1–E20, layers, risk), Version Graph (graph, storage, merge algorithm, validators).
- **Core/Config:** shared models and configuration.
- **ML:** embeddings and NLI used by semantic engine and merge validators.
- **Persistence:** Git repo (prompts) and Git Notes (metadata per commit).

---

## 3. Main flows (high level)

**Commit:** detect changed prompts → parse and diff (old vs new) → compute risk → block or create commit → attach metadata to commit (operators, risk) and update version graph.

**Diff:** load old and new prompt content → parse → component-wise compare → detect operators (E1–E20) → distance and risk → return diff result.

**Merge:** take base, branch A, branch B and their operators → structural conflict (same component in both)? → semantic conflicts from dependency graph → build merged prompt → run validators (X4, X5, X7, X8, C1) on flagged pairs → AUTO_MERGE or conflict result.

---

## 4. UML diagrams

For a single high-level UML component view, see [architecture_uml.md](architecture_uml.md).
