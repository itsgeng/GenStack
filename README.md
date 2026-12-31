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

In a new Codex chat, type `$genstack` followed by the outcome, constraints and how to check the result.

```text
$genstack Build a web app that lets me trim audio on a waveform, preview the clip, and export it as a WAV.
```

### With a general LLM

Download [GenStack.html](GenStack.html) and open it locally. Enter the target, select **Other LLMs** and copy the full prompt into a chat. You can also paste the [plain instructions](GenStack.md) followed by `$Genstack` and your target. The builder works offline. It generates text and sends nothing.

## How it works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/genstack-dark.svg">
  <img src="docs/genstack.svg" width="760" alt="The Lead assigns worker and reviewer pairs. Unclear reviews escalate. The Lead builds accepted parts, a new pair verifies the build, and the user approves or requests revisions.">
</picture>

[Editable Mermaid diagram](docs/workflow.md) · [Replay a sample project](examples/walkthrough.md)

- **Plan.** The Lead names the project, researches the target and defines checks for the complete workflow and each subsystem. It schedules check-ins around expected finish times.
- **Work in pairs.** Every new task gets a fresh High worker and Light reviewer. A failed check goes back for repair. Uncertainty goes to a fresh High reviewer, then to the Max Lead. The Lead can replace a stuck pair with a short handoff.
- **Build.** The Lead connects the pieces, resolves gaps and runs the result. A fresh pair checks the exact build. Changes trigger another build and another check.
- **Decide.** Review the result, evidence, limitations and alternatives considered. Request changes to restart the loop in the same project. Only your explicit approval closes it.

## What the host supplies

GenStack is a portable set of instructions. Independent agents, reasoning controls, project creation, tools and scheduled wake-ups depend on your host. A single chat can perform sequential self-checks and disclose the difference. It cannot keep working after a turn without host support. Parallel agents use additional tokens. Set any time or usage limits in the target.

The optional [local ledger](genstack/references/ledger.md) uses Python 3.9+ to record assignments, evidence, revisions and approval. It checks the order of events. The Lead verifies the evidence and who approved the work. Keep run data private.

[Codex launch notes](genstack/references/codex.md) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
