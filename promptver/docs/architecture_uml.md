# Prompt Versioning Tool — UML (Global View)

High-level UML component view of the system. No file names or implementation details.

---

## 1. Component diagram — full system

### PlantUML

```plantuml
@startuml
title Prompt Versioning Tool — Full System Architecture

package "Interfaces" {
  [CLI]
  [Git Hooks]
  [Web API]
}

package "Domain" {
  package "Git" {
    [Detect / Retrieve / Commit / Notes]
  }
  package "YAML" {
    [Parse / Validate / Load]
  }
  package "Semantic Engine" {
    [Diff / Operators E1–E20 / Layers / Risk]
  }
  package "Version Graph" {
    [Graph / Storage / Merge / Validators]
  }
}

package "Core" {
  [Models / Schema / Config]
}

package "ML" {
  [Embeddings / NLI]
}

package "Persistence" {
  [Git Repo]
  [Git Notes]
}

[CLI] --> [Detect / Retrieve / Commit / Notes]
[CLI] --> [Parse / Validate / Load]
[CLI] --> [Diff / Operators E1–E20 / Layers / Risk]
[CLI] --> [Graph / Storage / Merge / Validators]
[Git Hooks] --> [Detect / Retrieve / Commit / Notes]
[Web API] --> [Parse / Validate / Load]
[Web API] --> [Diff / Operators E1–E20 / Layers / Risk]
[Web API] --> [Graph / Storage / Merge / Validators]

[Parse / Validate / Load] --> [Models / Schema / Config]
[Diff / Operators E1–E20 / Layers / Risk] --> [Models / Schema / Config]
[Diff / Operators E1–E20 / Layers / Risk] --> [Embeddings / NLI]
[Graph / Storage / Merge / Validators] --> [Models / Schema / Config]
[Graph / Storage / Merge / Validators] --> [Embeddings / NLI]

[Detect / Retrieve / Commit / Notes] --> [Git Repo]
[Detect / Retrieve / Commit / Notes] --> [Git Notes]
[Graph / Storage / Merge / Validators] --> [Git Notes]
@enduml
```

---

## 2. Mermaid (global view)

```mermaid
flowchart TB
  subgraph Interfaces
    CLI[CLI]
    Hooks[Git Hooks]
    Web[Web API]
  end

  subgraph Domain
    Git[Git: detect, retrieve, commit, notes]
    YAML[YAML: parse, validate, load]
    Sem[Semantic Engine: diff, operators, layers, risk]
    VG[Version Graph: graph, storage, merge, validators]
  end

  subgraph Support
    Core[Core / Config]
    ML[ML: embeddings, NLI]
  end

  subgraph Persistence
    Repo[Git Repo]
    Notes[Git Notes]
  end

  CLI --> Git
  CLI --> YAML
  CLI --> Sem
  CLI --> VG
  Hooks --> Git
  Web --> YAML
  Web --> Sem
  Web --> VG

  YAML --> Core
  Sem --> Core
  Sem --> ML
  VG --> Core
  VG --> ML
  Git --> Repo
  Git --> Notes
  VG --> Notes
```

---

## 3. How to render

| Format    | Where to paste |
|-----------|----------------|
| **PlantUML** | [plantuml.com/plantuml](https://www.plantuml.com/plantuml/uml) or VS Code PlantUML extension |
| **Mermaid**   | [mermaid.live](https://mermaid.live) or any Mermaid-capable Markdown viewer |
