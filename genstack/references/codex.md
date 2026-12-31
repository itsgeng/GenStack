# Running GenStack in Codex

Use this mapping when these capabilities are exposed. Prefer the live tool descriptions if names or limits change. The registered skill name is `$genstack`.

## Launcher

1. Resolve the authorized workspace and project. Use `list_projects` if needed. For a new target, choose a short unused folder name. Preserve existing source. Check the current thread ID from the host, such as `CODEX_THREAD_ID`. With local Python, follow [the ledger reference](ledger.md) and run `init` once. The project is now `launching`. Existing project, feedback or retry? Read `show` first and follow the routing rules below.
2. For an authorized launch use **`create_thread`** in the sidebar with the correct project target, `title: "<Name> | Lead Agent"` and `thinking: "max"`. Keep the default model and speed unless requested. Never use `spawn_agent` for the Lead. Pass a short first message like this, with the actual values and exact target.

   ```text
   GenStack Lead handoff
   You are the new Lead in this separate thread. Read <absolute SKILL.md> and references/codex.md.
   Project <absolute folder> in <host project>. Launcher <thread ID>. Scope <permissions and limits>.
   Verify this thread and the reserved checkpoint. Bind once. Start the live dashboard immediately. Never launch another Lead.
   The exact target follows.
   <target>
   ```

3. Verify via `read_thread` with `includeTurns: false`. Match the returned ID, title, workspace and Max effort. Check the checkpoint once the Lead binds. Provide the host's created-thread link or receipt. Only report success after both IDs agree. Keep user-facing work and sign-off in the Lead thread. Relay feedback only when authorized and preserve the user's exact words.
4. If a tool or explicit permission is missing, stop and explain how to open the required new thread. Never start a swarm in the launcher. For an uncertain create result, check `list_threads`, inspect the actual handoff and reconcile the checkpoint. Do not blindly repeat creation or identify a thread by title alone.

## Lead and subsequent turns

- On handoff, read the checkpoint and verify the target, launcher and project. Use your own host thread ID and `read_thread` to confirm a separate visible thread, the expected title, project and Max effort before `bind`. A subagent or an unrelated chat must stop. Never substitute a supplied ID for the actual host ID. Once bound, `show` must agree before planning.
- A bound project always routes to its recorded `thread_id`. In another chat, link to the existing Lead. In that Lead, restore state and continue. Never `init` or `bind` again on a wake, retry or rejection. Leave approved projects closed.
- With Python use the bundled CLI for every change. Do not write a second checkpoint script. For a local deliverable include the project-relative `file` and its `sha256` in the build event. At handoff require `phase=awaiting_approval`, matching `revision` and `build.revision`, checks for each goal and no wake. Read back every feedback update. If a legacy checkpoint fails validation preserve it and reconcile the original evidence first.

## Immediately after binding

Start [the dashboard](dashboard.md) before the first worker assignment. Spawn one `low` setup agent with fresh context alongside planning. Open the page once and link it in the Lead thread. On a resume, check existing status and reuse the view.

## Delegation and wake-ups

1. Check live capacity and supported efforts. The full installer requests 100 concurrent subagents across the session. This is a ceiling. Use only useful pairs, reserve slots for audits and queue overflow. Do not edit host settings during a run. With `spawn_agent` use `fork_turns="none"` and unique task IDs. Map the skill's rubric to `reasoning_effort="high"`, `"xhigh"` or `"max"` for workers and Hard reviewers, including integration. Use `"low"` for Soft reviewers and the dashboard agent. Keep the default model unless requested. Record actual efforts and report any fallback.
2. Give each role a narrow brief. Tell reviewers to inspect the current artifact without editing it. Specify the evidence and ETA needed. Use follow-up on the same worker only for that task's repair. Remove the old writer's access to the assignment before replacing a pair.
3. Reconcile active agents and completions against the checkpoint. While runnable work exists, dispatch it. Otherwise use `wait_agent` with a timeout to the earliest useful ETA, clamped to host limits. On every return, read new results, dispatch, update the checkpoint and re-arm if still active. A wait ends with the live session.
4. If the run needs a wake beyond the turn and the host permits it, schedule a single verified, project-specific Lead heartbeat. Record its ID, stop condition and next due time. Reuse or replace only that wake. On resume, confirm the project and cycle are active before dispatch. Cancel it on approval wait, pause, cancellation, terminal blockage or completion. Announce scheduling failure and use an in-session timeout if possible.
5. The Lead assembles and exercises the result. Route the exact output to the integration pair. Relay the deliverable and decision log, keep the thread available for user feedback and create no approval reminders.

The ledger computes a recommended deadline. A host wait or scheduling tool performs the actual wake.
