# Replay a CSV tool project

This simulated run shows how GenStack handles an uncertain review. The ledger records the example events. It does not launch agents, build the CSV tool or run its tests.

## Replay the ledger

From the repository root, run the [offline replay](replay.py) with Python 3.9 or later. It needs only the standard library.

```sh
python examples/replay.py
```

The script gives its subprocesses two simulated thread IDs. In a live project, the launcher and the new Orchestrator each run their own commands from separate threads.

1. The launcher runs `init` to create `CsvDemo` in phase `launching` at version `0`.
2. The Orchestrator runs `bind` to claim the project and begin planning at version `1`.
3. The same Orchestrator runs `apply` with the [event batch](events.json), advancing the ledger to version `2`.

Look for `phase` set to `awaiting_approval`, `revision` set to `csv-v1` and `next_wake_utc` set to `null` in the printed JSON. The script removes the temporary project automatically, so you can rerun the example.

## Follow the review

The Soft reviewer sees an extra line in the output. Is it another record or part of a quoted note? The reviewer marks the result `UNDECIDED`. A fresh Hard reviewer parses the output and confirms that the note still contains its line break.

Once both components pass, the Orchestrator connects the CSV reader, duplicate filter and writer. A fresh integration pair checks the exact build, including a header-only file. Its pass triggers a separate final review. A new reviewer combines quoted commas, empty fields and duplicates to challenge the result before the user sees it.

## Example handoff

> **csv-v1** keeps Bo's first row, then Ada's, and drops Bo's duplicate. The two-line note stays in one field. A header-only file returns just the header.
>
> I chose an in-memory set for small files. It avoids a temporary database but uses more memory as unique rows accumulate. A disk-backed SQLite index would suit larger files.
>
> **Awaiting your approval.** Do you approve csv-v1, or what would you like changed?

In a real run, attach the build and evidence. Only after an explicit reply should the Orchestrator record `approve` or `reject` with the current `revision`, `cycle` and a `user_ref` pointing to that reply. Include requested changes in `feedback` on rejection. Silence leaves the project open.
