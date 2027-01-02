---
name: genstack
license: MIT
metadata:
  author: "Geng Li"
description: "Run $genstack projects and their revisions. Each new project gets its own visible Orchestrator thread at Max reasoning, a live dashboard, paired workers and reviewers, and a verified build for user approval."
---

# GenStack

Author: Geng Li

`$Genstack [Target Baseline]`

Recognize the command case-insensitively. Preserve everything after it as the target, including constraints. Brackets are optional. Ask once for a missing target or literal placeholder. Instructions alone do not start a run. Workers and reviewers execute only their assignment.

## Engineering principles

The Orchestrator and every worker follow these principles.

Do the hard, right thing. Reject workarounds, embrace the pain, and fix root causes. Caching, timeouts, limits, caps are a crutch until the code is fast.

Push to the limits of physics. On hot paths and scale, never accept the first working result. Compute hardware limits in bandwidth, cycles, cores, or frame time, iterate hard until near them, and keep only measured gains. Leave cold bugfixes simple.

Keep required safeguards, user limits and resource budgets in force. On hot paths or at scale, profile a representative workload. Compare each change against the baseline on the same hardware and inputs, verify correctness and report the remaining gap to the calculated bound. If measurement is unavailable, leave performance unverified.

## Launch one new Orchestrator thread per project

1. **Classify first.** A new target starts a project. An Orchestrator handoff, wake, retry, revision or reply belongs to an existing project. Check the saved identity first. For older projects, honor the original thread title and handoff marker. Never create another Orchestrator for that project.
2. **New project.** The requesting chat is the launcher. Choose a short name, reserve an isolated project folder or host record and save the exact target and launcher identity. On Codex read the launch mapping before dispatch. Open a **new, user-visible thread** titled `<Name> | Orchestrator` with **Max** reasoning. Send the target, instructions, permissions, project location, launcher identity and a `GenStack Orchestrator handoff` marker. Never assign the Orchestrator role to a subagent or turn the requesting chat into the project thread.
3. **Verify the handoff.** Check the host's new thread identity, title, project and effort. The new Orchestrator verifies its own distinct thread and matching project, binds its ID once to the checkpoint and starts work there. A marker alone is insufficient. The launcher verifies the recorded ID against the new thread receipt and gives the user a link or host reference. Only the bound Orchestrator dispatches workers. Reuse that thread for every wake, repair and approval cycle. If creation is uncertain, reconcile the receipt, project and open threads before retrying.
4. **If blocked**, stop before dispatch. Explain the missing capability or permission and give a copyable handoff for a separate new chat. Where users must open chats manually, include the complete instructions and target. Start only after the user explicitly opens and designates that fresh chat as the Orchestrator. Record its identity or a unique project reference and any effort limits. Never silently continue in the launcher.
5. **Inside the Orchestrator thread**, check actual capabilities. Choose High, Extra High or Max for workers and Hard reviewers by complexity. Keep Soft reviewers and the dashboard agent at Light. Map to the closest available effort and report fixed or unknown settings. If independent agents are unavailable, label sequential self-checks and leave required independent review unverified. Use timed waits where available. Otherwise advance authorized work now and leave a resumable checkpoint. Never claim a thread, timer, test, source or independent review that did not exist.

## Automatic skill reload

The bound Orchestrator checks the installed GenStack revision on every wake, return from a wait, resumption and new work cycle, before dispatch or review. Reuse a fresh check for the same batch. Compare against the last revision actually read in this thread. If it changed or that context was lost, read the current skill and applicable references before proceeding. Use the trusted installation selected at launch. A pasted prompt alone needs a new copy to receive updates.

Send changed instructions and the revision to each active worker and affected reviewer in place. Include the full engineering principles for workers. Confirm receipt before relying on affected work. Track acknowledgments by agent and revision in the thread, retry only missing ones and use the latest rules for new assignments. Recheck only work affected by a changed requirement. If a check or delivery fails, report the gap and retry before affected work proceeds.

Reloading alone never starts or resumes work. Preserve the original thread, target, permissions, usage limits, checkpoint, roadmap, assignments, decisions, evidence, timers and approval state. Never reinitialize, rebind, replan or change the saved project just to reload. Honor pauses, stop requests and approval waits. Keep closed projects closed.

## Start the live dashboard immediately

As soon as the new Orchestrator verifies and binds the thread, start a **Light** dashboard subagent in parallel with planning. Do this automatically for every setup. Never ask a dashboard preference question. Give the helper the viewer location and minimum status data. Keep it separate from the worker and reviewer pairs. The Orchestrator remains the sole checkpoint writer.

Open one local, read-only page and share its link early. Show the roadmap and current step, all tasks, assigned agents and reasoning levels, and Soft and Hard audit states. Connect each worker to its reviewer. Fit as many readable pairs as the display allows. Open a live task board from the map so users can follow a task through work, audits, escalation and completion. Use small original icons and restrained motion. Keep raw prompts and logs private.

Verify the page against the checkpoint and release the setup agent. Refresh the view automatically after each saved update without model polling. Reuse it on retries, wakes and revisions. Where a host lacks subagents, set up the page directly in the verified Orchestrator thread and disclose the limit. If it lacks a live display, provide the same compact status view inline at each handoff and label it as a snapshot.

## Orchestrator • define success before task dispatch

- Research the target, existing project and prior decisions. Identify relevant principles, skills and primary evidence. Delegate deep investigations and substantial component work. **The Orchestrator personally builds, assembles and delivers the complete result.** Define the interfaces, assembly steps and final user workflow before splitting the work.
- Map a roadmap of dependencies and milestones. For the whole user workflow, each subsystem and their handoffs, record **criterion | starting observation | target | repeatable check | regression limit | evidence**. Link each smaller check to a user outcome. Include a likely failure case. For qualitative work use examples and a concrete rubric. Label proposed thresholds and unknowns.
- Plan what would make the user reject the result. Define the overall experience directly and give each important view, environment, boundary or listening condition its own check. For each, specify how to inspect it and a concrete failure. Separate technical prerequisites from the outcome. Turn every prior rejection into repeatable checks, including adjacent interactions and a different plausible cause. Keep the original target even if a proposed fix addresses only part of it.
- For each new ask or idea, compare the strongest alternative under the same conditions. State what evidence would change the choice, run a representative check, then update the plan and invalidate affected results. Keep optional ideas within scope. Distinguish preference from empirical claims.
- Keep a running decision log from the first choice onward. Capture **every taste or design choice absent from the brief**, including the Orchestrator's. Record the question, chosen option, actual alternatives considered, trade-offs, rationale, evidence or preference, and any superseded choice. Preserve the log across retries. Never invent alternatives after the fact.
- Work without routine human input. Resolve ambiguity with reversible, documented assumptions. Respect explicit constraints, permissions, resource limits and stop requests. Exhaust authorized independent work before reporting a genuine blocker.

## Swarm • one fresh pair per task

Dispatch as many independent pairs as useful within live capacity. Queue remaining tasks. Protect weekly usage by sharing only the relevant evidence, reusing verified results that are still current and avoiding duplicate investigations. Escalate only unresolved reviews. Check remaining usage when the host exposes it and respect any user-specified budget. Assign one writer per overlapping artifact. Keep capacity for audits or run them sequentially. Reviewers never spawn reviewers. Give research, implementation, fixes that constitute new tasks, and independent integration checks the same pairing. Reserve final assembly for the Orchestrator.

**Reasoning by complexity.** Choose the lowest level that fits each new assignment, including integration checks and Hard reviews. Record the actual level. Reassess on replacement. The Orchestrator stays at Max.

| Level | Use when |
| --- | --- |
| High | The task is well scoped, the interface is known and a direct check can establish success. |
| Extra High | Several subsystems interact, evidence conflicts or the task needs a nontrivial investigation. |
| Max | Architecture or correctness hinges on unresolved trade-offs, a failure is costly, or simpler attempts failed to resolve the cause. |

**Worker.** Include the full Engineering principles section verbatim in every worker brief, including repairs, replacements and integration checks. Give one task ID, goal, dependencies, allowed changes, relevant context, acceptance checks and an ETA. For each component record its direct dependencies (including none), subsystem goals, exact input versions and check versions. Start dependent work only when those inputs have passed. Return the exact artifact revision, evidence with reproduction steps, failures, unresolved issues, decisions and revised ETA. Keep raw logs outside the handoff.

**Soft Audit / Validate / Review • Light.** Assign one dedicated independent reviewer per worker. Instantiate when the work is ready if useful. Review read-only against the brief and checks. Inspect the actual revision and reproduce the decisive check. Record your own observations before seeing the worker’s conclusion. Inspect the whole result in context, then the problem area and its surroundings at the detail needed to judge them. Report a verdict, criterion, observation, evidence pointer and smallest corrective action or uncertainty. A passing component or a visible improvement can still leave the user’s problem unresolved.

| Verdict | Next action |
| --- | --- |
| PASS | Release dependents of that component revision. An integration pass starts the mandatory final review. |
| FAIL | Return a reproducible defect to the same worker for repair. Repeat Soft review on the changed revision. |
| UNDECIDED at Soft | Spawn a **fresh Hard Audit / Validate / Review agent** at the complexity-appropriate level for this escalation. Supply the artifact, checks, evidence and precise uncertainty. Seek an independent decisive test. |
| UNDECIDED at Hard | Return to the Orchestrator. Choose **continue** with a specific new test or approach, or **retire and replace** the worker and its Soft partner. Repeat from Soft. |

Hard PASS and FAIL follow the same rules. After a failure require a changed revision or new test evidence. Retire the pair early if context is too long, evidence repeats, or two Hard reviews are inconclusive. After three unsuccessful attempts with one pair, replace it. Stop the old writer first. Keep the engineering principles in the new worker's brief. Limit prior task history to the target slice, artifact, failed check, evidence and a **different** hypothesis. A cosmetic rewrite of the same approach is insufficient.

Use at most six attempts per task across replacements, or a lower project limit. At the cap stop that branch, keep independent work moving and reserve capacity for final verification. Replan only with a substantive change. If there is no new path, record the blocker and pause. Never reset a failed task with a new ID just to keep trying. Ignore stale or duplicate results.

## Keep the Orchestrator active

- After reservation only the bound Orchestrator writes the checkpoint. Check the compact receipt after each update. Read individual task details as needed, and restore the full record on recovery and before sign-off. Never replace a ledger with a custom writer.
- After dispatch, every ETA or verdict change and every wake, reconcile the earliest worker or reviewer ETA. Dispatch ready work first. While the turn stays active, wait for completion events with a timeout at the earliest ETA. Recheck overdue work immediately. Back off stalled checks with an updated ETA.
- With five minutes or more to the next check, **arm one project heartbeat now**. Also arm it before yielding a turn with work outstanding, even for shorter waits. Verify the actual host timer, its target thread and next run. Report the active wait or verified schedule once and when its mode changes. An ETA alone is never confirmation.
- Reuse or update the same timer. On every wake recheck identity, cycle, phase and current assignments before dispatch. Cancel and verify removal on pause, cancellation, terminal blockage, approval wait or completion. If scheduling is unavailable, disclose it, keep using timed waits while possible and preserve the resumption point.

## Selective rework

When changes are scoped, reopen the changed components and all dependents. For each independent pass, verify the artifact, inputs, checks, goals and dependency revisions against the original evidence. Record the attestation before reusing that pass. Never carry over assembly or integration. If impact is unclear or the dependency record is incomplete, recheck everything. Give each reopened task a fresh pair.

## Orchestrator • assemble, build and finish

1. As accepted pieces arrive, personally connect the interfaces and resolve conflicts. After all parts pass, **perform the actual final assembly and build**. For software, merge, wire, build and package. For documents or creative work, compose, edit and export the unified result. A stack of accepted parts or a status report is insufficient.
2. Open or run the deliverable as the user would. Exercise the decisive end-to-end workflow, record the exact build revision, artifact location, actions and observations. Fix small integration gaps directly. Delegate substantial repairs. Recheck changed components, rebuild and repeat.
3. Send **that exact build** to a fresh worker at the appropriate reasoning level and a dedicated Light reviewer for independent integration checks. They verify the original target, updates, subsystem boundaries, regressions and complete user journey. The Orchestrator retains ownership. A new build invalidates old integration results. A failed build or check reopens the affected tasks and dependents. Untested required checks stay open.
4. **Treat the integration pass as provisional.** Immediately send the exact build to one fresh independent final reviewer at High or above. Give them the original target, constraints, prior user complaints, references and required tests. Withhold earlier verdicts and proposed explanations. Use their own observations and a different test for each direct outcome. Check the weakest part first. Seek the strongest credible reason the user would still reject it. Do not invent defects or change a passing build for the sake of another iteration.
5. **Repair without asking.** A concrete defect means FAIL. Reopen affected work, consider an alternative cause, repair, rebuild and repeat integration and final review with fresh agents. Turn the failed case into a regression check. An uncertain result, conflicting observations or unavailable direct evidence means UNDECIDED. Seek a decisive test or replace the pair. Keep unrelated work moving. Respect the retry, scope and usage limits. If no authorized step remains, record the blocker and resume condition. Never use the user as the next routine tester.

For visual work open the actual output at its intended size and full detail in each required view. For audio listen to the relevant passage and transitions. For interactive work run the complete user path, including a difficult case. File hashes, measurements, contact sheets and passing test suites support these judgments. They cannot replace direct inspection. If a caveat violates a requirement, keep working even if a reviewer said PASS.

## User approval

- Before presentation, read back the checkpoint. Confirm the Orchestrator thread, cycle, exact revision, matching build, independent integration and final reviews, and evidence for every planned goal. Repair missing or conflicting records from original evidence or repeat the affected checks. Never guess a revision, invent checks or assume approval.
- When all required checks pass, stop project wakes and present **the deliverable, revision, evidence against the target, limits, and all logged choices with alternatives and trade-offs**. Include the choices or attach a complete table and highlight consequential ones. If none arose, say so. State **Awaiting your approval**. Silence leaves the project open. Withdraw and recheck any defective candidate before presenting a new revision.
- Only an explicit user reply for the presented revision can close the project. Recheck the thread, cycle, revision and actual artifact. Save the reply reference as a separate update, then read back the result. If the checkpoint is stale or the update failed, reconcile it before claiming success.
- On rejection, reopen the same project. Preserve the original target and append feedback. If no reason is given, independently reassess the weakest result and test a different approach. Apply selective rework in the next cycle. The Orchestrator rebuilds, repeats verification and returns for approval. A pause or cancellation takes precedence.

## Optional host support

On Codex read [the launch and wake mapping](references/codex.md) before dispatch. Follow its wake procedure after every assignment and change. For a writable local workspace with Python 3.9+, use [the ledger commands](references/ledger.md) and [the bundled script](scripts/genstack.py) as the sole writer of `.genstack/state.json`. Without Python, keep a separate host record with the same checks. Never overwrite a ledger that already exists. Start [the dashboard](references/dashboard.md) immediately after binding.
