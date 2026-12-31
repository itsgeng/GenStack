# GenStack

Author: Geng Li

GenStack takes a lot of inspiration from our overlord [Poteto](https://x.com/poteto)’s [pstack](https://github.com/cursor/plugins/tree/main/pstack). Most of us have weekly usage limits, so I built this to help us get more done before we hit them. It keeps each agent’s context short and saves the heavier reviews for the tricky calls. Hope it helps.

Give an AI agent a target. The Lead plans the work, assigns a worker and reviewer to each task, then **assembles, builds and tests the complete deliverable**. You get the result, the checks and the design choices it made along the way.

[Install](#install) · [Start a project](#start-a-project) · [Live dashboard](#live-dashboard) · [Workflow diagram](#how-it-works)

## Install

### Codex

The full installer puts GenStack in `~/.agents/skills/genstack` and sets the [Codex concurrent subagent limit](https://developers.openai.com/codex/config-reference/) to **100** for all projects using your Codex home. It backs up changed files and leaves unrelated settings alone. The Lead chooses how many agents to use for each project. The host and your usage limits still apply.

With Node.js, Git and Python 3.11 or later, run this once and start a fresh Codex session.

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

Each new project opens **one new sidebar thread** named `<Name> | Lead Agent` at Max reasoning. For this example, look for `Audio Trimmer | Lead Agent`. The Lead plans, runs the swarm and delivers the build there. Keep feedback in that thread so revisions use the same checkpoint.

If your host needs explicit permission to create threads, include “Open a new sidebar thread for the Lead Agent” in your request. If it cannot create the thread, GenStack stops before dispatch and gives you a handoff for a fresh chat.

### With a general LLM

Download [GenStack.html](GenStack.html) and open it locally. Enter the target, select **Other LLMs** and copy the full prompt into a chat. You can also paste the [plain instructions](GenStack.md) followed by `$Genstack` and your target. The builder works offline. It generates text and sends nothing.

### Live dashboard

A Light agent opens and checks the dashboard as soon as the Lead connects its new thread to the project. While the Lead plans and builds, the page shows the current roadmap step, who’s working on each task and which reviews have passed. Select a task for details or press `/` to search.

![Audio Trimmer demo showing the roadmap, worker and reviewer pairs, and live audit status](docs/dashboard.png)

[Download the animated demo](examples/dashboard.html) and open the HTML file locally. It replays a simulated Audio Trimmer project.

For a real run, reopen `.genstack/dashboard.html` at any time. The [local dashboard](genstack/references/dashboard.md) updates from saved checkpoints without a server or extra model calls. Keep the `.genstack` folder private. Hosts without a live display show status snapshots at handoffs.

## How it works

The example shows three parallel tasks. The Lead adds a fresh worker and a dedicated Soft reviewer for each task. Only the affected pair repeats a failed check.

<p align="center">
  <img src="docs/workflow.svg" width="720" alt="A new Max Lead thread starts the live dashboard with a Light agent and sends tasks to parallel High, Extra High or Max workers, each paired with a Light Soft auditor. Unclear checks escalate to a Hard auditor and then the Lead. The Lead builds, an independent pair tests the result and the user approves or requests revisions.">
</p>

[Editable Mermaid diagram](docs/workflow.md) · [Replay a sample project](examples/walkthrough.md)

<details>
<summary>Square diagram</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/genstack-dark.svg">
  <img src="docs/genstack.svg" width="760" alt="The Lead starts the dashboard and assigns worker and reviewer pairs. Unclear reviews escalate. The Lead builds accepted parts, a new pair verifies the build, and the user approves or requests revisions.">
</picture>

</details>

- **Plan.** The Lead researches the target and defines checks for the complete workflow and each subsystem. It schedules check-ins around expected finish times.
- **Work in pairs.** Every new task gets a fresh worker and a Light reviewer. The Lead chooses High for well-defined work, Extra High for complex dependencies and Max for the hardest decisions. A failed check goes back for repair. Uncertainty goes to a fresh Hard reviewer at the appropriate level, then to the Max Lead. The Lead can replace a stuck pair with a short handoff.
- **Build.** The Lead connects the pieces, resolves gaps and runs the result. A fresh pair checks the exact build. Changes trigger another build and another check.
- **Decide.** Review the result, evidence, limitations and alternatives considered. Request changes to restart the loop in the same project. Only your explicit approval closes it.

## What the host supplies

GenStack is a portable set of instructions. It needs a separate Lead chat for each project. If you open one manually, paste the full handoff there and designate it as the Lead. The host controls reasoning levels, independent agents and scheduled wake-ups. Without independent agents, the Lead labels self-checks and leaves independent review open. Parallel agents use additional tokens. Set any time or usage limits in the target.

The [local ledger](genstack/references/ledger.md) uses Python 3.9+ to bind a project to its Lead thread and record assignments, evidence, revisions and approval. It can read older SHA-256 handoffs and backs them up before upgrading. Keep run data private.

[Codex launch notes](genstack/references/codex.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
