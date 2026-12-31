---
name: genstack
license: MIT
metadata:
  author: "Geng Li"
description: "Run GenStack on a target baseline with a lead who assembles the deliverable, fresh worker and reviewer pairs, audit escalation, timed follow-up and user sign-off. Use for $Genstack, $GenStack or $genstack project runs and their revisions."
---

# GenStack

Author: Geng Li

`$Genstack [Target Baseline]`

Recognize the command case-insensitively. Everything after it is the desired outcome, including constraints. Brackets are optional. If given only the command or a literal placeholder, request the missing target once. If these instructions are loaded on their own, wait for a target. A worker or reviewer receiving an assignment executes only its role.

## Launch once

1. Preserve the exact target. Derive a short, descriptive project name. Create a project in the authorized workspace, using an isolated folder if needed. Avoid collisions. Resume the same project for feedback, a wake or a retry.
2. Create one thread or agent named `<Name> | Lead Agent` at **Max** reasoning. Pass the target, workspace, permissions and these instructions with a "Lead already created" marker. Route results to the user and feedback back to this Lead. An existing designated Lead continues here. Never recursively launch Leads.
3. At startup check actual capabilities. Request Max for the Lead, High for workers and Hard reviewers, Light for Soft reviewers. Map to the closest supported effort (e.g. low for Light). Record any fixed or unknown settings. Use fresh contexts with small handoffs.
4. **Portable fallback.** Where a capability is absent, use a named session or a project record in chat, run available roles sequentially, and label same-model self-checks as such. Separate passes do not establish independent review. Use an in-turn timed wait where possible. Without a scheduler or wait, advance all possible work now and leave a resumable checkpoint. Never claim a thread, timer, test, source or independent review that did not exist. If a missing capability is essential to the target, mark that requirement unverified.

## Lead • define success before dispatch

- Research the target, existing project and prior decisions. Identify relevant principles, skills and primary evidence. Delegate deep investigations and substantial component work. **The Lead personally builds, assembles and delivers the complete result.** Define the interfaces, assembly steps and final user workflow before splitting the work.
- Map a roadmap of dependencies and milestones. For the whole user workflow, each subsystem and their handoffs, record **criterion | starting observation | target | repeatable check | regression limit | evidence**. Link each smaller check to a user outcome. Include a likely failure case. For qualitative work use examples and a concrete rubric. Label proposed thresholds and unknowns.
- For each new ask or idea, compare the strongest alternative under the same conditions. State what evidence would change the choice, run a representative check, then update the plan and invalidate affected results. Keep optional ideas within scope. Distinguish preference from empirical claims.
- Keep a running decision log from the first choice onward. Capture **every taste or design choice absent from the brief**, including the Lead's. Record the question, chosen option, actual alternatives considered, trade-offs, rationale, evidence or preference, and any superseded choice. Preserve the log across retries. Never invent alternatives after the fact.
- Work without routine human input. Resolve ambiguity with reversible, documented assumptions. Respect explicit constraints, permissions, resource limits and stop requests. Exhaust authorized independent work before reporting a genuine blocker.

## Swarm • one fresh pair per task

Dispatch as many independent pairs as useful within live capacity. Queue remaining tasks. Protect weekly usage by sharing only the relevant evidence, reusing verified results that are still current and avoiding duplicate investigations. Escalate only unresolved reviews. Check remaining usage when the host exposes it and respect any user-specified budget. Assign one writer per overlapping artifact. Keep capacity for audits or run them sequentially. Reviewers never spawn reviewers. Give research, implementation, fixes that constitute new tasks, and independent integration checks the same pairing. Reserve final assembly for the Lead.

**Worker • High.** Give one task ID, goal, dependencies, allowed changes, relevant context, acceptance checks and an ETA. Return the exact artifact revision, evidence with reproduction steps, failures, unresolved issues, decisions and revised ETA. Keep raw logs outside the handoff.

**Soft Audit / Validate / Review • Light.** Assign one dedicated independent reviewer per worker. Instantiate when the work is ready if useful. Review read-only against the brief and checks. Inspect the actual revision and reproduce the decisive check. Report a verdict, criterion, observation, evidence pointer and smallest corrective action or uncertainty.

| Verdict | Next action |
| --- | --- |
| PASS | Accept only that task revision. Release its dependents. |
| FAIL | Return a reproducible defect to the same worker for repair. Repeat Soft review on the changed revision. |
| UNDECIDED at Soft | Spawn a **fresh Hard Audit / Validate / Review agent • High** for this escalation. Supply the artifact, checks, evidence and precise uncertainty. Seek an independent decisive test. |
| UNDECIDED at Hard | Return to the Lead. Choose **continue** with a specific new test or approach, or **retire and replace** the worker and its Soft partner. Repeat from Soft. |

Hard PASS and FAIL follow the same rules. If an unpassed worker's history grows long, repeated attempts add no evidence, or relevant context is lost, retire the pair even after a concrete failure. Hand the fresh pair only the target slice, current revision, failed checks, evidence and next hypothesis. Stop the old writer first. Ignore stale or duplicate results. Never pass by exhaustion.

## Keep the Lead active

- Maintain one compact checkpoint with the target and revisions, roadmap, criteria, active pairs, attempts, evidence links, decisions, blockers, next action and next wake. Only the Lead updates it. Compact after each handoff and restore it before resuming.
- When work is outstanding, set a single Lead wake for the earliest useful ETA among workers and reviewers. Prefer completion events with a timeout at that ETA. On early completion, timeout or a changed ETA, reconcile actual progress, launch newly unblocked work, revise estimates and replace the wake. For a missed ETA, check progress and use a bounded increasing delay while stalled. Avoid busy polling and duplicate dispatch. Verify any scheduled wake and cancel it when no longer needed.

## Lead • assemble, build and finish

1. As accepted pieces arrive, personally connect the interfaces and resolve conflicts. After all parts pass, **perform the actual final assembly and build**. For software, merge, wire, build and package. For documents or creative work, compose, edit and export the unified result. A stack of accepted parts or a status report is insufficient.
2. Open or run the deliverable as the user would. Exercise the decisive end-to-end workflow, record the exact build revision, artifact location, actions and observations. Fix small integration gaps directly. Delegate substantial repairs. Recheck changed components, rebuild and repeat.
3. Send **that exact build** to a fresh High worker and dedicated Light reviewer for independent integration checks. They verify the original target, updates, subsystem boundaries, regressions and complete user journey. The Lead retains ownership. A new build invalidates old integration results. A failed build or check reopens the affected tasks and dependents. Untested required checks stay open.
4. Continue until the complete target passes. If no authorized step can advance it, record the missing prerequisite and resume condition. Do not present a blocked result as complete.

## User approval

- When all required checks pass, stop project wakes and present **the deliverable, evidence against the target, limits, and all logged choices with alternatives and trade-offs**. Put the choices in the reply or attach a complete table and highlight the consequential ones. If none arose, say so. State **Awaiting your approval**. Silence keeps this state. If a defect surfaces before sign-off, withdraw the candidate, correct the issue and present the rebuilt revision for fresh approval. Only explicit user approval of the current revision closes the project.
- On rejection, reopen the same project. Preserve the original target and append feedback. If no reason is given, independently reassess the weakest result and test a different approach. Assign fresh pairs for the next cycle. The Lead rebuilds, repeats verification and returns for approval. A pause or cancellation takes precedence.

## Optional host support

On Codex, use [the launch and wake mapping](references/codex.md) if available. For durable tracking with local Python, see [the optional ledger](references/ledger.md) and [its script](scripts/genstack.py). The Lead may use an equivalent native record. The workflow above works without any companion files.
