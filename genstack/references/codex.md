# Running GenStack in Codex

Use this mapping when these capabilities are exposed. Prefer the live tool descriptions if names or limits change. The registered skill name is `$genstack`.

## Launcher

1. Resolve the authorized workspace and project. Use `list_projects` if needed. For a new target, choose a short unused folder name. Preserve existing source. Check the current thread ID from the host, such as `CODEX_THREAD_ID`. With local Python, follow [the ledger reference](ledger.md) and run `init` once. The project is now `launching`. Existing project, feedback or retry? Read `show` first and follow the routing rules below.
2. For an authorized launch use **`create_thread`** in the sidebar with the correct project target, `title: "<Name> | Orchestrator"` and `thinking: "max"`. Keep the default model and speed unless requested. Never use `spawn_agent` for the Orchestrator. Pass a short first message like this, with the actual values and exact target.

   ```text
   GenStack Orchestrator handoff
   You are the new Orchestrator in this separate thread. Run python "<absolute skill folder>/scripts/genstack.py" refresh and read both returned instructions. Without Python read <absolute SKILL.md> and references/codex.md directly. Follow automatic reload on subsequent turns.
   Project <absolute folder> in <host project>. Launcher <thread ID>. Scope <permissions and limits>.
   Verify this thread and the reserved checkpoint. Bind once. Start the live dashboard immediately. Never launch another Orchestrator.
   The exact target follows.
   <target>
   ```

3. Verify via `read_thread` with `includeTurns: false`. Match the returned ID, title, workspace and Max effort. Check the checkpoint once the Orchestrator binds. Provide the host's created-thread link or receipt. Only report success after both IDs agree. Keep user-facing work and sign-off in the Orchestrator thread. Relay feedback only when authorized and preserve the user's exact words.
4. If a tool or explicit permission is missing, stop and explain how to open the required new thread. Never start a swarm in the launcher. For an uncertain create result, check `list_threads`, inspect the actual handoff and reconcile the checkpoint. Do not blindly repeat creation or identify a thread by title alone.

## Orchestrator thread and subsequent turns

- On handoff, read the checkpoint and verify the target, launcher and project. Use your own host thread ID and `read_thread` to confirm a separate visible thread, the expected title, project and Max effort before `bind`. A subagent or an unrelated chat must stop. Never substitute a supplied ID for the actual host ID. Once bound, `show` must agree before planning.
- Route each bound project to its recorded `thread_id`. Older projects may still have a `<Name> | Lead Agent` title and a `GenStack Lead handoff` marker. Match these against the original reservation and host identity. Keep the existing thread and title. In another chat, link to it. In the bound thread, restore state and continue. Never `init` or `bind` again on a wake, retry or rejection. Leave approved projects closed.
- With Python use the bundled CLI for every change. Do not write a second checkpoint script. For a local deliverable include the project-relative `file` and its `sha256` in the build event. At handoff require `phase=awaiting_approval`, matching `revision` and `build.revision`, checks for each goal, the independent final review on the same build and no wake. Read back every feedback update. If a legacy checkpoint fails validation preserve it and reconcile the original evidence first.

## Automatic reload in the bound thread

Use the installed `scripts/genstack.py` from the original skill path. On handoff or a reload-only message, run `refresh` without a project or any write command. This also works when an older ledger cannot be read. Keep `skill_revision` in thread context only after reading both returned instructions. On every wake, resumption, return from a wait and new work cycle, run `show PROJECT --compact --known-skill REV` before dispatch or review. Use `unknown` for REV if you lost the loaded revision.

- On `reload: true` read both returned instructions and reopen relevant references from that installation, including the ledger rules before the next write. Apply [automatic skill reload](../SKILL.md#automatic-skill-reload) in this thread. Send the updated brief to each still-active worker and changed criteria to active reviewers via their existing agent IDs. Request a short revision acknowledgment. Reconcile pending deliveries even if a later check says `reload: false`. Never restart idle or finished agents for a refresh.
- On `reload: false` keep the loaded instructions. Use the revision you actually read for the next comparison. If any receipt shows a different revision, run `refresh --known REV` before the next action. A digest alone does not confirm a reload. On `skill_error` or incomplete output, keep the last verified context and retry the read. Check the receipt before retrying any write.
- With no Python, compare the installed instructions and references directly at the same points. Disclose unavailable checks. No extra timer, background polling or GitHub fetch is needed.

## Immediately after binding

Start [the dashboard](dashboard.md) before the first worker assignment. Spawn one `low` setup agent with fresh context alongside planning. Open the page once and link it in the Orchestrator thread. On a resume, check existing status and reuse the view.

## Delegation and wake-ups

1. Check live capacity and supported efforts. The full installer requests 100 concurrent subagents across the session. This is a ceiling. Use only useful pairs, reserve slots for audits and queue overflow. Do not edit host settings during a run. With `spawn_agent` use `fork_turns="none"` and unique task IDs. Map the skill's rubric to `reasoning_effort="high"`, `"xhigh"` or `"max"` for workers and Hard reviewers, including integration. Use `"low"` for Soft reviewers and the dashboard agent. Keep the default model unless requested. Record actual efforts and report any fallback.
2. Give each role a narrow brief. Copy the full Engineering principles section from [SKILL.md](../SKILL.md#engineering-principles) into each worker message, since fresh agents start without the parent conversation. Tell reviewers to inspect the current artifact without editing it and reproduce any claimed speedup. Specify the evidence and ETA needed. Use follow-up on the same worker only for that task's repair. Remove the old writer's access to the assignment before replacing a pair.
3. Dispatch unblocked work first. After each write, use the compact receipt. Read `show PROJECT --task ID` only for the evidence needed. Read full `show PROJECT` for recovery, handoff and sign-off. See the [ledger reference](ledger.md) for scoped rework and retry guards.
4. When the integration pass returns `retry_action=challenge`, dispatch a fresh reviewer immediately with `fork_turns="none"` and High or higher reasoning. Follow the [final review protocol](ledger.md#independent-final-review). A failed final review means repair and rebuild in this thread. An undecided review needs another test. Do not ask for approval yet.
5. Follow the wake procedure below before waiting or ending the turn. The Orchestrator still assembles the result and has a fresh pair exercise the exact final build. Never schedule reminders to approve.

## Wake procedure

Use `python /path/to/skill/scripts/genstack.py wake PROJECT --known-skill REV` immediately before waiting. Apply any refreshed instructions first. Add `--leaving` if this turn will end with work still outstanding. This read-only command returns the current version, cycle, bound thread, action and relevant times. It cannot start a host timer.

| Action | Orchestrator response |
| --- | --- |
| `wait` | For short in-session work use `wait_agent` with `timeout_ms` clamped to host limits. On early return process results immediately. A host wait ends with the turn. If the scheduler is unavailable, keep the turn active while possible. |
| `arm` | **Create a heartbeat** in the bound Orchestrator thread. The default threshold is five minutes to the earliest outstanding ETA. The request stays active for that ETA while you arrange the timer. Leaving a turn requests a heartbeat even for shorter waits. |
| `scheduled` | Keep the one verified heartbeat. While active, still use timed waits for early completion. |
| `replace` | Recheck the recorded ID. Update that timer for the new cycle and ETA. If it has expired or must be removed, verify removal, record cancellation and compute a new action. |
| `check` | Reconcile actual completions now. If a task is still active, obtain a revised ETA, update it and recompute. Never redispatch work just because the clock expired. |
| `cancel` | Remove only the recorded project timer. Verify removal and record cancellation before resuming a paused project. |
| `stop` | No future timed work. Handle ready work, retry decisions, assembly or sign-off as indicated by the receipt. |

For `arm`, use Codex's local `automation_update` with kind `heartbeat` targeting the verified Orchestrator thread. Look for an existing timer for this project and thread before creating one, including after interruption. Choose the nearest supported wake to the earliest ETA. Include the project path, thread identity, current cycle, due time and stop conditions in a short prompt. Use a bounded schedule when supported. Verify the next occurrence actually exists. A timer can advance while the thread is busy without starting another turn. Check the deadline yourself on each return from a wait. When updating, preserve unrelated settings.

A suitable wake instruction is “Check the bound GenStack project in this thread. Verify its path, thread, cycle and saved state. Check the installed skill with `show PROJECT --compact --known-skill REV` using the revision last read in this thread or `unknown`. Apply any updated instructions in place. Stop and retire this timer if the cycle has changed, the project is paused, blocked, cancelled, awaiting approval or closed. Otherwise reconcile completions, handle overdue tasks and update the existing wake. Never create another Orchestrator or send approval reminders.”

Read back the host ID, target, active state and next run. Record a [wake receipt](ledger.md#host-wake-receipts) only after verification. On a collision, reread the latest ledger and reconcile the host timer before retrying. Recheck host state on resume. If the host cannot schedule or verify the wake, clean up any partial timer, record the limitation and keep working with bounded in-session waits. Never claim delivery solely because the scheduler advanced its deadline.
