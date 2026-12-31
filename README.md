# GenStack

Author: Geng Li

GenStack takes a lot of inspiration from our overlord [Poteto](https://x.com/poteto)’s [pstack](https://github.com/cursor/plugins/tree/main/pstack). Most of us have weekly usage limits, so I built this to help us get more done before we hit them. It keeps each agent’s context short and saves the heavier reviews for the tricky calls. Hope it helps.

Give an AI agent a target. The Lead plans the work, assigns a worker and reviewer to each task, then **assembles, builds and tests the complete deliverable**. You get the result, the checks and the design choices it made along the way.

## Install

Run this in a terminal with Git and a current [Node.js LTS](https://nodejs.org/) installed.

```sh
npx skills add itsgeng/GenStack -g
```

The [Skills CLI](https://skills.sh/docs/cli) installs GenStack across your projects. Omit `-g` to install it only in the current repository.

**Using Codex?** You can skip the terminal and paste this into a Codex chat instead. Choose just one install method.

```text
$skill-installer https://github.com/itsgeng/GenStack/tree/main/genstack
```

<details>
<summary>Manual installation</summary>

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

## How it works

The example shows three parallel tasks. The Lead adds a fresh worker and a dedicated Soft reviewer for each task. Only the affected pair repeats a failed check.

<p align="center">
  <img src="docs/workflow.svg" width="720" alt="A new Max Lead thread sends tasks to parallel High workers, each paired with a Light Soft auditor. Unclear checks escalate to a High Hard auditor and then the Lead. The Lead builds, an independent pair tests the result and the user approves or requests revisions.">
</p>

[Editable Mermaid diagram](docs/workflow.md) · [Replay a sample project](examples/walkthrough.md)

<details>
<summary>Square diagram</summary>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/genstack-dark.svg">
  <img src="docs/genstack.svg" width="760" alt="The Lead assigns worker and reviewer pairs. Unclear reviews escalate. The Lead builds accepted parts, a new pair verifies the build, and the user approves or requests revisions.">
</picture>

</details>

- **Plan.** The Lead researches the target and defines checks for the complete workflow and each subsystem. It schedules check-ins around expected finish times.
- **Work in pairs.** Every new task gets a fresh High worker and Light reviewer. A failed check goes back for repair. Uncertainty goes to a fresh High reviewer, then to the Max Lead. The Lead can replace a stuck pair with a short handoff.
- **Build.** The Lead connects the pieces, resolves gaps and runs the result. A fresh pair checks the exact build. Changes trigger another build and another check.
- **Decide.** Review the result, evidence, limitations and alternatives considered. Request changes to restart the loop in the same project. Only your explicit approval closes it.

## What the host supplies

GenStack is a portable set of instructions. It needs a separate Lead chat for each project. If you open one manually, paste the full handoff there and designate it as the Lead. The host controls reasoning levels, independent agents and scheduled wake-ups. Without independent agents, the Lead labels self-checks and leaves independent review open. Parallel agents use additional tokens. Set any time or usage limits in the target.

The [local ledger](genstack/references/ledger.md) uses Python 3.9+ to bind a project to its Lead thread and record assignments, evidence, revisions and approval. It can read older SHA-256 handoffs and backs them up before upgrading. Keep run data private.

[Codex launch notes](genstack/references/codex.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
