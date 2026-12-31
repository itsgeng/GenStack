# GenStack workflow

Each task gets a new worker and an independent reviewer. The Lead owns the final build and verifies that it meets the target.

```mermaid
flowchart TD
  U["Target baseline"] --> L["Lead · Max<br/>Research, roadmap, checks and ETAs"]
  L --> W["One fresh worker per task · High"]
  W --> S["Dedicated Soft audit · Light"]
  S -->|Fail| R["Repair and retest"]
  R --> W
  S -->|Unclear| H["Fresh Hard audit · High"]
  H -->|Fail| R
  H -->|Unclear| D{"Lead decision"}
  D -->|New approach| W
  D -->|History too long| X["Retire pair and send a short handoff"]
  X --> W
  S -->|Pass| P{"All parts passed?"}
  H -->|Pass| P
  P -->|No| W
  P -->|Yes| B["Lead assembles, builds and runs the result"]
  B --> I["A fresh pair tests the exact build"]
  I -->|Failure| L
  I -->|Pass| A{"User reviews the build,<br/>evidence and alternatives"}
  A -->|Revisions| L
  A -->|Explicit approval| C["Complete"]
  classDef role fill:#fff,color:#000,stroke:#000,stroke-width:1.5px
  classDef lead fill:#000,color:#fff,stroke:#888,stroke-width:1.5px
  class U,W,S,R,H,X,P,I,A role
  class L,D,B,C lead
```

The Lead wakes on completion or at the earliest useful ETA, revisits uncertain claims and records design choices throughout the run. A long, unsuccessful task gets a fresh pair even after a clear failure. Silence at the approval step leaves the current revision open.

[Square diagram](genstack.svg) · [Dark version](genstack-dark.svg) · [Worked example](../examples/walkthrough.md)
