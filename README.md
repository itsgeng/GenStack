# GenStack

Author: Geng Li

GenStack takes a lot of inspiration from our overlord [Poteto](https://x.com/poteto)’s [pstack](https://github.com/cursor/plugins/tree/main/pstack). Most of us have weekly usage limits, so I built this to help us get more done before we hit them. It keeps each agent’s context short and saves the heavier reviews for the tricky calls. Hope it helps.

Give GenStack a target. The Orchestrator plans the work, pairs each worker with a reviewer, then **assembles, builds and tests the complete deliverable**. A fresh reviewer tries to find what the first checks missed. If they find a defect, GenStack fixes it and repeats both reviews before handing the result to you.

[Install](#install) · [Start a project](#start-a-project) · [Live dashboard](#live-dashboard) · [Workflow diagram](#how-it-works) · [Final review](#before-genstack-asks-for-approval)

## Install

### Codex

The full installer puts GenStack in `~/.agents/skills/genstack` and sets the [Codex concurrent subagent limit](https://developers.openai.com/codex/config-reference/) to **100** for all projects using your Codex home. It backs up changed files and leaves unrelated settings alone. The Orchestrator chooses how many agents to use for each project. The host and your usage limits still apply.

With Node.js, Git and Python 3.11 or later, run this command to install or update GenStack. Start a fresh Codex session after the first install. For existing projects, see [automatic skill reload](#automatic-skill-reload).

```sh
npx --yes --allow-git=root --package=github:itsgeng/GenStack genstack
```

The [`--allow-git=root` flag](https://docs.npmjs.com/cli/v12/using-npm/config/#allow-git) lets npm 12 fetch GenStack from GitHub for this command only. It leaves your npm settings unchanged.

From a downloaded checkout, run `python install.py` instead. Add `--dry-run` to preview the changes. The installer updates `agents.max_concurrent_threads_per_session` in `$CODEX_HOME/config.toml`, normally `~/.codex/config.toml`. It prints backup paths when it replaces a skill or updates existing settings. To undo the limit change, restore just that setting from the backup.

<details>
<summary>Skill only, with existing agent limits</summary>

The [Skills CLI](https://skills.sh/docs/cli) and Codex's built-in skill installer copy the skill without running GenStack's configuration step. These routes are useful for other hosts or keeping your existing Codex settings.

```sh
npx skills add itsgeng/GenStack -g
```

Or paste this into Codex.

```text
$skill-installer https://github.com/itsgeng/GenStack/tree/main/genstack
```

For a manual install, copy the [genstack folder](genstack/) into your host’s skills directory. In Codex, use `~/.agents/skills/genstack/` for personal use or `.agents/skills/genstack/` in one repository.

</details>

## Start a project

In Codex, type `$genstack` followed by the outcome, constraints and how to check the result.

```text
$genstack Build a web app that lets me trim audio on a waveform, preview the clip, and export it as a WAV.
```

Each new project opens **one sidebar thread** named `<Name> | Orchestrator` at Max reasoning. For this example, look for `Audio Trimmer | Orchestrator`. The Orchestrator plans, runs the swarm and delivers the build there. Keep feedback in that thread so revisions use the same checkpoint. Existing projects keep their original thread and title.

If your host needs explicit permission to create threads, include “Open a new sidebar thread for the Orchestrator” in your request. If it cannot create the thread, GenStack stops before dispatch and gives you a handoff for a fresh chat.

### With a general LLM

Download [GenStack.html](GenStack.html) and open it locally. Enter the target, select **Other LLMs** and copy the full prompt into a chat. You can also paste the [plain instructions](GenStack.md) followed by `$Genstack` and your target. The builder works offline. It generates text and sends nothing.

### Live dashboard

A Light agent opens and checks the dashboard when the Orchestrator connects its new thread to the project. The **Agent map** shows the current roadmap step and up to eight worker and reviewer pairs per row, depending on screen width. Select **Show more** to expand the map in place.

![Audio Trimmer demo showing the roadmap, worker and reviewer pairs, and live audit status](docs/dashboard.png)

Select a pair to follow its task, or open the **Task board** to see every task by stage. Cards move as the Orchestrator saves progress. Select a card for its agents, reasoning levels and latest verdict. The board shows when a build needs final review, a repair or a new plan. Press `/` to search and `Esc` to go back.

<details>
<summary>See the expanded task board</summary>

![Task board with a selected task and five columns for work, Soft and Hard audits, decisions and passed tasks](docs/task-board.png)

</details>

[Download the animated demo](examples/dashboard.html) and open the HTML file locally. It replays a simulated Audio Trimmer project.

For a real run, reopen `.genstack/dashboard.html` at any time. The [local dashboard](genstack/references/dashboard.md) updates from saved checkpoints without a server or extra model calls. Keep the `.genstack` folder private. Hosts without a live display show status snapshots at handoffs.

## How it works

This example shows three tasks running in parallel. Each worker has a dedicated Light reviewer. Follow a failed check through the left branch, an uncertain verdict through the middle, or a passing result down the right.

<p align="center">
  <img src="docs/workflow.svg" width="720" alt="The Orchestrator researches the target, sets the roadmap, checks and ETAs, then assigns three worker and reviewer pairs. Failed checks lead to repair, replacement or replanning. Unclear checks escalate to a Hard reviewer. The Orchestrator builds the result. A fresh pair verifies it, a new reviewer challenges it, and the user approves or requests changes.">
</p>

[Editable Mermaid diagram](docs/workflow.md) · [Replay a sample project](examples/walkthrough.md)

<details>
<summary>Square diagram</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/genstack-dark.svg">
  <img src="docs/genstack.svg" width="760" alt="The Orchestrator plans the work, pairs each worker with a reviewer and resolves escalations. Revisions reopen affected tasks and their dependents. Every build goes through integration and independent final review.">
</picture>

</details>

- **Plan.** The Orchestrator researches the target, lays out the roadmap and sets checks and ETAs for each task.
- **Work in pairs.** Every new task gets a fresh worker and a Light reviewer. The Orchestrator chooses High for well-defined work, Extra High for complex dependencies and Max for the hardest decisions. A failed check goes back for repair. Uncertainty goes to a fresh Hard reviewer at the appropriate level, then to the Orchestrator. The Orchestrator can replace a stuck pair with a short handoff.
- **Build.** The Orchestrator connects the pieces, resolves gaps and runs the result. A fresh pair checks the exact build. Its pass triggers an independent final review.
- **Review again.** A fresh reviewer gets the original brief and any previous complaints. They try a different way to expose a defect in each user-facing outcome. A failure sends the work back for repair, a new build and fresh reviews. Uncertainty triggers further testing.
- **Decide.** Review the result, evidence, limitations and alternatives considered. Request changes to restart the loop in the same project. Only your explicit approval closes it.

### Before GenStack asks for approval

A valid WAV can still clip the first note. A screenshot can look right while the keyboard controls fail. GenStack separates technical checks from direct tests of what the user sees, hears or does. The Orchestrator records a rejection condition for each important case, including past feedback, and keeps testing until those checks pass or it reaches a real blocker.

The first integration pass is provisional. A new reviewer at High reasoning or above gets the brief and previous user feedback without the earlier verdicts. They try a different test for each user-facing requirement. A failed build must change before it can go through both reviews again. Only you can approve the result.

The [local ledger](genstack/references/ledger.md#independent-final-review) records who inspected the build, which tests they tried and what they observed. It blocks incomplete reviews. Judgment still depends on the reviewers and their access to the actual work.

**Upgrading an existing project?** New plans use these review rules automatically. Existing plans keep their original records until the Orchestrator replans in the same thread.

### Automatic skill reload

After you install an update, the Orchestrator checks the local skill when it wakes, resumes or starts a new work cycle. If the contents changed, it reads the new instructions and passes them to active workers and affected reviewers. It keeps the same thread, progress, decisions and approval state. Paused projects stay paused.

For a project started before [automatic reload](genstack/references/codex.md#automatic-reload-in-the-bound-thread), send the existing Orchestrator this once.

> Reload the installed GenStack skill in this thread. Preserve the checkpoint and current status. Apply the new instructions to active agents without restarting work.

These checks use the local installation. They never download updates or add a polling timer. If you use the standalone prompt in a chat without file access, paste the updated instructions into that chat.

## How GenStack limits repeat work

- **Short updates.** After each save, the Orchestrator sees what changed, any blockers and the next action. It can inspect one task or recover the full [project record](genstack/references/ledger.md).
- **Scoped revisions.** If you ask the trimmer to snap cuts to zero crossings, GenStack rechecks how it selects, previews and exports the clip. An independent keyboard shortcut can keep its passing review if the Orchestrator verifies its revision, inputs, dependencies and checks. When the impact is unclear, GenStack rechecks everything. A fresh pair always tests the rebuilt app.
- **Retry limits.** A repair needs a changed revision or new evidence. Repeated findings, two inconclusive Hard reviews or three unsuccessful attempts with one pair trigger a replacement. The default limit is six attempts per task across pairs. At the limit the Orchestrator replans or pauses.

## How the Orchestrator tracks ETAs

For short tasks, the Orchestrator stays in the current turn and waits for a completion or the earliest ETA. If the next check is **five minutes or more** away, or the turn is about to end with work outstanding, it requests one scheduled check in the same thread.

On supported hosts, the dashboard shows **Heartbeat scheduled** only after the Orchestrator verifies the timer, thread and next run. If scheduling is unavailable, it reports the limitation and uses timed waits while the session stays active. Scheduled checks stop when the project pauses, reaches user review or finishes. See the [Codex scheduling instructions](genstack/references/codex.md#wake-procedure).

## What the host supplies

GenStack is a portable set of instructions. It needs a separate Orchestrator chat for each project. If you open one manually, paste the full handoff there and designate it as the Orchestrator. The host controls reasoning levels, independent agents and scheduled checks. Without independent agents, the Orchestrator labels self-checks and leaves independent review open. Parallel agents use additional tokens. Set any time or usage limits in the target.

The [local ledger](genstack/references/ledger.md) uses Python 3.9+ to bind a project to its Orchestrator thread and record assignments, evidence, revisions and approval. It can read older SHA-256 handoffs and backs them up before upgrading. Keep run data private.

[Codex launch notes](genstack/references/codex.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
