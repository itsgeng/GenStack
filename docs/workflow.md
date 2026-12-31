# GenStack workflow

Each project opens in a fresh Max Lead thread. A Light agent opens and verifies the [live dashboard](../genstack/references/dashboard.md) while the Lead plans the work. Revisions stay in that thread.

The three worker and reviewer pairs below illustrate how the swarm scales. The Lead chooses High, Extra High or Max reasoning for each worker and Hard reviewer based on task complexity. A failed check sends only the affected task back for repair.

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
  U["Target baseline"] --> L["Lead thread · Max<br/>Research, roadmap, checks and ETAs"]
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
  V -->|Fail| R["Repair and retest"]
  R -->|Recheck| swarm
  V -->|Unclear| H["Fresh Hard audit"]
  H -->|Fail| R
  H -->|Unclear| D{"Lead decision"}
  D -->|New approach| R
  D -->|History too long| X["Retire pair and send a short handoff"]
  X --> R
  V -->|Pass| P{"All parts passed?"}
  H -->|Pass| P
  P -->|No| swarm
  P -->|Yes| B["Lead assembles, builds and runs the result"]
  B --> I["A fresh pair tests the exact build"]
  I -->|Failure| L
  I -->|Pass| A{"User reviews the build,<br/>evidence and alternatives"}
  A -->|Revisions| L
  A -->|Explicit approval| C["Complete"]
  classDef role fill:#161b22,color:#f0f6fc,stroke:#8b949e,stroke-width:1px
  classDef lead fill:#f0f6fc,color:#0d1117,stroke:#f0f6fc,stroke-width:1px
  class U,M,swarm,W1,W2,W3,S1,S2,S3,V,R,H,X,P,I,A role
  class L,D,B,C lead
```

The Lead wakes on completion or at the earliest useful ETA, revisits uncertain claims and records design choices throughout the run. A long, unsuccessful task gets a fresh pair even after a clear failure. Silence at the approval step leaves the current revision open.

[GitHub diagram](workflow.svg) · [Square diagram](genstack.svg) · [Dark version](genstack-dark.svg) · [Worked example](../examples/walkthrough.md)
