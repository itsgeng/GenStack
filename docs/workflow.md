# GenStack workflow

Each project opens in a fresh Orchestrator thread at Max reasoning. A Light agent opens and verifies the [live dashboard](../genstack/references/dashboard.md) while the Orchestrator plans the work. Revisions stay in that thread.

The three worker and reviewer pairs below illustrate how the swarm scales. The Orchestrator chooses High, Extra High or Max reasoning for each worker and Hard reviewer based on task complexity. A failed check reopens the affected task. A revision also reopens tasks that depend on the changed work.

```mermaid
---
config:
  theme: base
  themeVariables:
    background: "#0d1117"
    primaryTextColor: "#f0f6fc"
    lineColor: "#8b949e"
    edgeLabelBackground: "#0d1117"
    fontFamily: "Arial, sans-serif"
    fontSize: "14px"
  flowchart:
    nodeSpacing: 18
    rankSpacing: 32
    padding: 9
---
flowchart TD
  U["Target baseline"] --> L["Orchestrator · Max<br/>Research, roadmap, checks and ETAs"]
  L -.-> M["Live dashboard<br/>Light agent"]
  L --> swarm["Agent swarm"]
  swarm --> W1["Worker 1 · High"]
  swarm --> W2["Worker 2 · Extra High"]
  swarm --> W3["Worker 3 · Max"]
  W1 --> S1["Soft audit 1 · Light"]
  W2 --> S2["Soft audit 2 · Light"]
  W3 --> S3["Soft audit 3 · Light"]
  S1 --> V{"Soft verdict<br/>for this task"}
  S2 --> V
  S3 --> V
  V -->|Fail| R{"Retry with<br/>this pair?"}
  R -->|Yes, repair and retest| swarm
  R -->|No| D{"Orchestrator<br/>decision"}
  V -->|Unclear| H["Fresh Hard audit"]
  H -->|Fail| R
  H -->|Unclear| D
  D -->|At task limit| T["Replan or pause"]
  D --> X["Try a new approach<br/>or replace the pair"]
  X -->|Repair and retest| swarm
  V -->|Pass| P{"All parts passed?"}
  H -->|Pass| P
  P -->|No| swarm
  P -->|Yes| B["Orchestrator assembles,<br/>builds and runs the result"]
  B --> I["A fresh pair tests the exact build"]
  I -->|Failed build| L
  I -->|Provisional pass| F["A new reviewer challenges the result"]
  F -->|Defect, rebuild| L
  F -->|Unclear, test again| D
  F -->|Pass| A{"User reviews the build,<br/>evidence and alternatives"}
  A -->|Revise affected tasks| L
  A -->|Explicit approval| C["Complete"]
  classDef role fill:#161b22,color:#f0f6fc,stroke:#8b949e,stroke-width:1px
  classDef orchestrator fill:#f0f6fc,color:#0d1117,stroke:#f0f6fc,stroke-width:1px
  class U,M,swarm,W1,W2,W3,S1,S2,S3,V,R,H,T,X,P,I,F,A role
  class L,D,B,C orchestrator
```

The Orchestrator researches the target, builds a roadmap and defines checks for each milestone. It tracks the earliest ETA and adjusts the plan as results arrive.

A repair needs a changed revision or fresh evidence. Repeated failures or a long, unsuccessful history call for a fresh pair and a short handoff. The default limit is six attempts per task across pairs. At the limit, the Orchestrator replans or pauses.

When the scope of a revision is known, the Orchestrator [verifies independent results](../genstack/references/ledger.md) before reusing them. If the impact is unclear, it rechecks everything. Every rebuilt deliverable gets a fresh integration check and a separate [final review](../genstack/references/ledger.md#independent-final-review). Only explicit user approval closes the project.

[GitHub diagram](workflow.svg) · [Square diagram](genstack.svg) · [Dark version](genstack-dark.svg) · [Worked example](../examples/walkthrough.md)
