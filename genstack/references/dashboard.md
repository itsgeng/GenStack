# Live dashboard

1. **At bind**, the CLI creates `.genstack/dashboard.html` and `dashboard-data.js` with the initial planning state. Immediately spawn one fresh Light setup agent (`low` on Codex) alongside planning. Give it the absolute script and project paths. Its only job is viewer startup and verification. No edits to `state.json`, deliverables or approvals.
2. The Orchestrator registers the real helper using `{"op":"dashboard","status":"starting","agent":"VIEWER_ID"}`. Follow [the ledger commands](ledger.md). If no slot is free, the page still updates while the Orchestrator queues the helper. Only record a real assignment.
3. Have the helper run `python /path/to/skill/scripts/genstack.py dashboard PROJECT --open` once on a local desktop. It refreshes the view and prints its path. Omit `--open` on a headless machine. Compare the displayed project, agents, tasks and roadmap with the short summary from the Orchestrator. Do not send complete checkpoints or raw evidence. If the host lacks subagents, have the verified Orchestrator perform this step and disclose the fallback.
4. The Orchestrator links the page immediately and checks the result. Record `ready` or `error` with the same helper ID. Release the helper when done. Do not start another agent or open duplicate tabs on a routine wake. If a refresh fails, preserve the committed version and retry the dashboard command without replaying the event.

Use short clear task names in `goal` and keep detailed instructions in the worker brief. Include actual worker and reviewer IDs. Advance `milestone` as the project moves. Without custom milestones the viewer follows the standard phases.

The viewer reads its local data every 1.6 seconds while visible. No server or model polling is needed. Each successful ledger write refreshes the data. It shows assigned agents including waiting reviewers and the dashboard setup agent. Pausing animation leaves live updates on.

The map fits one row of worker and reviewer pairs to the window. Select a pair to follow it on the **Task board**, or open the board directly to see all tasks grouped by stage. Use **Agent map** or Escape to go back. Both views use the same read-only checkpoint data.

The footer distinguishes an in-session ETA, a requested heartbeat, a confirmed host schedule and overdue or cancelled work. The task board flags verified reused passes and decisions to replace a pair or replan a task. After a provisional integration pass, the board shows the final review in the Hard audit column and distinguishes a required rebuild from a pending decision. Timer IDs, observations and private reasoning stay out of the dashboard.

Keep the folder private and the files together. Task names, agent IDs and the roadmap are visible. Full prompts, raw evidence, thread IDs, approval replies and history stay out of the viewer. Use a trusted project directory. If local display is unavailable, provide an inline snapshot and disclose what could not be verified.
