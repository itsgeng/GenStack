# Contributing to GenStack

Start with a small example of the behavior you want to change. Include the target, what happened and what you expected. Replace private prompts, account details, file paths and project artifacts with synthetic examples.

## Make a change

- Edit [the skill](genstack/SKILL.md) for changes to the workflow. Keep the portable instructions self-contained above the optional host section.
- Edit [the SVG](docs/genstack.svg) and [Mermaid source](docs/workflow.md) together when routing changes. The build creates the inverse diagram from the black and white SVG.
- Edit [the page template](tools/builder.template.html) for the local prompt builder. Keep it usable offline.
- For ledger changes, include a reproducible regression test and update [the event reference](genstack/references/ledger.md).

Run these from the repository root with Python 3.9 or newer. The tests use temporary local projects, synthetic replies and the standard library.

```sh
python tools/build.py
python tools/build.py --check
python -m unittest discover -s tests -v
```

For page changes, open `GenStack.html`, check both prompt formats with multiline input, and test keyboard navigation, clipboard fallback and the enlarged diagram at desktop and mobile widths.

Include the generated files in your change. Describe any checks you could not run. Contributions use the [MIT license](LICENSE).
