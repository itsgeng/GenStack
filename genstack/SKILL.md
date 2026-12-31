---
name: genstack
license: MIT
metadata:
  author: "Geng Li"
description: "Launch each new GenStack project in a fresh, visible Max Lead thread. The Lead sizes reasoning to each task, starts a live dashboard, assembles the result and handles sign-off. Use for $Genstack, $GenStack or $genstack runs and their revisions."
---

# GenStack

Author: Geng Li

`$Genstack [Target Baseline]`

Recognize the command case-insensitively. Preserve everything after it as the target, including constraints. Brackets are optional. Ask once for a missing target or literal placeholder. Instructions alone do not start a run. Workers and reviewers execute only their assignment.

## Launch one new Lead thread per project

1. **Classify first.** A new target starts a project. A Lead handoff, wake, retry, revision or reply belongs to an existing project. Check its saved identity before acting. Never create another Lead for that project.
2. **New project.** The requesting chat is the launcher. Choose a short name, reserve an isolated project folder or host record and save the exact target and launcher identity. On Codex read the launch mapping before dispatch. Open a **new, user-visible thread** titled `<Name> | Lead Agent` with **Max** reasoning. Send the target, instructions, permissions, project location, launcher identity and a `GenStack Lead handoff` marker. Never assign the Lead to a subagent, rename the requesting chat into the Lead or start project work there.
3. **Verify the handoff.** Check the host's new thread identity, title, project and effort. The new Lead verifies its own distinct thread and matching project, binds its ID once to the checkpoint and starts work there. A marker alone is insufficient. The launcher verifies the recorded ID against the new thread receipt and gives the user a link or host reference. Only the bound Lead dispatches workers. Reuse that thread for every wake, repair and approval cycle. If creation is uncertain, reconcile the receipt, project and open threads before retrying.
4. **If blocked**, stop before dispatch. Explain the missing capability or permission and give a copyable handoff for a separate new chat. Where users must open chats manually, include the complete instructions and target. Start only after the user explicitly opens and designates that fresh chat as the Lead. Record its identity or a unique project reference and any effort limits. Never silently continue in the launcher.
5. **Inside the Lead thread**, check actual capabilities. Choose High, Extra High or Max for workers and Hard reviewers by complexity. Keep Soft reviewers and the dashboard agent at Light. Map to the closest available effort and report fixed or unknown settings. If independent agents are unavailable, label sequential self-checks and leave required independent review unverified. Use timed waits where available. Otherwise advance authorized work now and leave a resumable checkpoint. Never claim a thread, timer, test, source or independent review that did not exist.

## Start the live dashboard immediately

As soon as the new Lead verifies and binds the thread, start a **Light** dashboard subagent in parallel with planning. Do this automatically for every setup. Never ask a dashboard preference question. Give the helper the viewer location and minimum status data. Keep it separate from the worker and reviewer pairs. The Lead remains the sole checkpoint writer.

Open one local, read-only page and share its link early. Show the roadmap and current step, all tasks, assigned agents and reasoning levels, and Soft and Hard audit states. Connect each worker to its reviewer. Use small original icons, restrained motion for active work and expandable detail for larger swarms. Keep raw prompts and logs private.

Verify the page against the checkpoint and release the setup agent. Refresh the view automatically after each saved update without model polling. Reuse it on retries, wakes and revisions. Where a host lacks subagents, set up the page directly in the verified Lead thread and disclose the limit. If it lacks a live display, provide the same compact status view inline at each handoff and label it as a snapshot.

## Lead • define success before task dispatch

- Research the target, existing project and prior decisions. Identify relevant principles, skills and primary evidence. Delegate deep investigations and substantial component work. **The Lead personally builds, assembles and delivers the complete result.** Define the interfaces, assembly steps and final user workflow before splitting the work.
- Map a roadmap of dependencies and milestones. For the whole user workflow, each subsystem and their handoffs, record **criterion | starting observation | target | repeatable check | regression limit | evidence**. Link each smaller check to a user outcome. Include a likely failure case. For qualitative work use examples and a concrete rubric. Label proposed thresholds and unknowns.
- For each new ask or idea, compare the strongest alternative under the same conditions. State what evidence would change the choice, run a representative check, then update the plan and invalidate affected results. Keep optional ideas within scope. Distinguish preference from empirical claims.
- Keep a running decision log from the first choice onward. Capture **every taste or design choice absent from the brief**, including the Lead's. Record the question, chosen option, actual alternatives considered, trade-offs, rationale, evidence or preference, and any superseded choice. Preserve the log across retries. Never invent alternatives after the fact.
- Work without routine human input. Resolve ambiguity with reversible, documented assumptions. Respect explicit constraints, permissions, resource limits and stop requests. Exhaust authorized independent work before reporting a genuine blocker.

## Swarm • one fresh pair per task

Dispatch as many independent pairs as useful within live capacity. Queue remaining tasks. Protect weekly usage by sharing only the relevant evidence, reusing verified results that are still current and avoiding duplicate investigations. Escalate only unresolved reviews. Check remaining usage when the host exposes it and respect any user-specified budget. Assign one writer per overlapping artifact. Keep capacity for audits or run them sequentially. Reviewers never spawn reviewers. Give research, implementation, fixes that constitute new tasks, and independent integration checks the same pairing. Reserve final assembly for the Lead.

**Reasoning by complexity.** Choose the lowest level that fits each new assignment, including integration checks and Hard reviews. Record the actual level. Reassess on replacement. The Lead stays at Max.

| Level | Use when |
| --- | --- |
| High | The task is well scoped, the interface is known and a direct check can establish success. |
| Extra High | Several subsystems interact, evidence conflicts or the task needs a nontrivial investigation. |
| Max | Architecture or correctness hinges on unresolved trade-offs, a failure is costly, or simpler attempts failed to resolve the cause. |

**Worker.** Give one task ID, goal, dependencies, allowed changes, relevant context, acceptance checks and an ETA. Return the exact artifact revision, evidence with reproduction steps, failures, unresolved issues, decisions and revised ETA. Keep raw logs outside the handoff.

**Soft Audit / Validate / Review • Light.** Assign one dedicated independent reviewer per worker. Instantiate when the work is ready if useful. Review read-only against the brief and checks. Inspect the actual revision and reproduce the decisive check. Report a verdict, criterion, observation, evidence pointer and smallest corrective action or uncertainty.

| Verdict | Next action |
| --- | --- |
| PASS | Accept only that task revision. Release its dependents. |
| FAIL | Return a reproducible defect to the same worker for repair. Repeat Soft review on the changed revision. |
| UNDECIDED at Soft | Spawn a **fresh Hard Audit / Validate / Review agent** at the complexity-appropriate level for this escalation. Supply the artifact, checks, evidence and precise uncertainty. Seek an independent decisive test. |
| UNDECIDED at Hard | Return to the Lead. Choose **continue** with a specific new test or approach, or **retire and replace** the worker and its Soft partner. Repeat from Soft. |

Hard PASS and FAIL follow the same rules. If an unpassed worker's history grows long, repeated attempts add no evidence, or relevant context is lost, retire the pair even after a concrete failure. Hand the fresh pair only the target slice, current revision, failed checks, evidence and next hypothesis. Stop the old writer first. Ignore stale or duplicate results. Never pass by exhaustion.

## Keep the Lead active

- Keep one checkpoint with the thread identity, target, cycle, revision, roadmap, criteria, active pairs, attempts, evidence, decisions, blockers and next wake. After reservation, only the bound Lead writes. Use the same format and writer throughout. Read back each update and restore the latest version before resuming. Never replace an existing ledger with custom JSON or another writer.
- When work is outstanding, set a single Lead wake for the earliest useful ETA among workers and reviewers. Prefer completion events with a timeout at that ETA. On early completion, timeout or a changed ETA, reconcile actual progress, launch newly unblocked work, revise estimates and replace the wake. For a missed ETA, check progress and use a bounded increasing delay while stalled. Avoid busy polling and duplicate dispatch. Verify any scheduled wake and cancel it when no longer needed.

## Lead • assemble, build and finish

1. As accepted pieces arrive, personally connect the interfaces and resolve conflicts. After all parts pass, **perform the actual final assembly and build**. For software, merge, wire, build and package. For documents or creative work, compose, edit and export the unified result. A stack of accepted parts or a status report is insufficient.
2. Open or run the deliverable as the user would. Exercise the decisive end-to-end workflow, record the exact build revision, artifact location, actions and observations. Fix small integration gaps directly. Delegate substantial repairs. Recheck changed components, rebuild and repeat.
3. Send **that exact build** to a fresh worker at the appropriate reasoning level and a dedicated Light reviewer for independent integration checks. They verify the original target, updates, subsystem boundaries, regressions and complete user journey. The Lead retains ownership. A new build invalidates old integration results. A failed build or check reopens the affected tasks and dependents. Untested required checks stay open.
4. Continue until the complete target passes. If no authorized step can advance it, record the missing prerequisite and resume condition. Do not present a blocked result as complete.

## User approval

- Before presentation, read back the checkpoint. Confirm the Lead thread, cycle, exact revision, matching build and independent review, and evidence for every planned goal. Repair missing or conflicting records from original evidence or repeat the affected checks. Never guess a revision, invent checks or assume approval.
- When all required checks pass, stop project wakes and present **the deliverable, revision, evidence against the target, limits, and all logged choices with alternatives and trade-offs**. Include the choices or attach a complete table and highlight consequential ones. If none arose, say so. State **Awaiting your approval**. Silence leaves the project open. Withdraw and recheck any defective candidate before presenting a new revision.
- Only an explicit user reply for the presented revision can close the project. Recheck the thread, cycle, revision and actual artifact. Save the reply reference as a separate update, then read back the result. If the checkpoint is stale or the update failed, reconcile it before claiming success.
- On rejection, reopen the same project. Preserve the original target and append feedback. If no reason is given, independently reassess the weakest result and test a different approach. Assign fresh pairs for the next cycle. The Lead rebuilds, repeats verification and returns for approval. A pause or cancellation takes precedence.

## Optional host support

On Codex follow [the launch and wake mapping](references/codex.md). For a writable local workspace with Python 3.9+, use [the ledger commands](references/ledger.md) and [the bundled script](scripts/genstack.py) as the sole writer of `.genstack/state.json`. Without Python, keep a separate host record with the same checks. Never overwrite a ledger that already exists. Start [the dashboard](references/dashboard.md) immediately after binding.
