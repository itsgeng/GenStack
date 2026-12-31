# Running GenStack in Codex

Use this mapping when these capabilities are exposed. Prefer the live tool descriptions if names or limits change. The registered skill name is `$genstack`.

## One Lead

- Create the short project name and a new folder in the authorized workspace. For an existing target project, preserve the source location and keep coordination state separate. Use a native project container if the host supports creating one. Report the actual folder or project used.
- Start a single named Lead with Max effort. Where authorized and supported, `create_thread` can use the project target, `title` set to `<Name> | Lead Agent` and `thinking` set to `max`. Include a short bootstrap with the skill path, full target, checkpoint, permitted scope, original reply destination and **Lead already created**. Wait for and relay the result to the requester. Route further user input to this same Lead.
- Otherwise use a fresh Lead agent with a safe internal ID and the requested display title in its brief. If child agents cannot delegate, keep the current coordinating thread as Lead and use its available effort. When allowed, set its title to the requested name. Do not open duplicate workspaces or start a second Lead on a resume.

## Delegation and wake-ups

1. Check available agent slots and effort levels. With `spawn_agent` use fresh context (for example `fork_turns="none"`), unique task IDs, and `reasoning_effort` set to `high` for a worker or Hard reviewer and `low` for Light. Keep the host's default model unless the project specifies one. Record any mismatch.
2. Give each role a narrow brief. Tell reviewers to inspect the current artifact without editing it. Specify the evidence and ETA needed. Use follow-up on the same worker only for that task's repair. Remove the old writer's access to the assignment before replacing a pair.
3. Reconcile active agents and completions against the checkpoint. While runnable work exists, dispatch it. Otherwise use `wait_agent` with a timeout to the earliest useful ETA, clamped to host limits. On every return, read new results, dispatch, update the checkpoint and re-arm if still active. A wait ends with the live session.
4. If the run needs a wake beyond the turn and the host permits it, schedule a single verified, project-specific Lead heartbeat. Record its ID, stop condition and next due time. Reuse or replace only that wake. On resume, confirm the project and cycle are active before dispatch. Cancel it on approval wait, pause, cancellation, terminal blockage or completion. Announce scheduling failure and use an in-session timeout if possible.
5. The Lead assembles and exercises the result. Route the exact output to the integration pair. Relay the deliverable and decision log, keep the thread available for user feedback and create no approval reminders.

The optional ledger computes a recommended deadline. A host wait or scheduling tool performs the actual wake.
