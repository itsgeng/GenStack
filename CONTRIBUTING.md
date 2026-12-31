# Contributing to GenStack

Start with a small example of the behavior you want to change. Include the target, what happened and what you expected. Replace private prompts, account details, file paths and project artifacts with synthetic examples.

## Make a change

- Edit [the skill](genstack/SKILL.md) for changes to the workflow. Keep the portable instructions self-contained above the optional host section.
- When routing changes, update the [README diagram](docs/workflow.svg), [Mermaid source](docs/workflow.md) and [square diagram](docs/genstack.svg) together. The build creates the inverse version of the square diagram.
- Edit [the page template](tools/builder.template.html) for the local prompt builder. Keep it usable offline.
- Edit the [dashboard template](genstack/assets/dashboard.html) and rebuild the synthetic [demo](examples/dashboard.html). For visual changes, refresh the [map](docs/dashboard.png) and [board](docs/task-board.png) previews from the demo at 1280 × 735. Never commit a project feed.
- For ledger changes, include a reproducible regression test and update [the event reference](genstack/references/ledger.md).

Run these from the repository root with Python 3.11 or newer to include the installer tests. The tests use temporary local projects, synthetic replies and the standard library.

```sh
python tools/build.py
python tools/build.py --check
python -m unittest discover -s tests -v
```

For page changes, open `GenStack.html`, check both prompt formats with multiline input, and test keyboard navigation, clipboard fallback and the enlarged diagram at desktop and mobile widths.

For dashboard changes, run `node tests/dashboard.cjs` with Playwright and Chromium installed. To use an existing Chrome executable, set `GENSTACK_CHROME` to its full path. This optional browser test uses a simulated feed and never touches a real project.

Include the generated files in your change. Describe any checks you could not run. Contributions use the [MIT license](LICENSE).
