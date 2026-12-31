# Replay a CSV tool project

This simulated run shows how GenStack handles an uncertain review. The ledger records the example events. It does not launch agents, build the CSV tool or run its tests.

## Replay the ledger

Run these commands once from the repository root with Python 3.9 or later. Use a fresh directory name in all three commands if `CsvDemo` already exists.

```sh
python genstack/scripts/genstack.py init . CsvDemo "Build a Python CLI that reads small UTF-8 CSV files from stdin and writes the header and first copy of each distinct data row to stdout in input order."
python genstack/scripts/genstack.py apply CsvDemo 0 --file examples/events.json
python genstack/scripts/genstack.py show CsvDemo
```

The whole [batch](events.json) advances the ledger from version `0` to `1`. Look for `phase` set to `awaiting_approval`, `revision` set to `csv-v1` and `next_wake_utc` set to `null`.

## Follow the review

The Soft reviewer sees an extra line in the output. Is it another record or part of a quoted note? The reviewer marks the result `UNDECIDED`. A fresh Hard reviewer parses the output and confirms that the note still contains its line break.

Once both components pass, the Lead connects the CSV reader, duplicate filter and writer. A fresh integration pair checks the exact build, including a header-only file.

## Example handoff

> **csv-v1** keeps Bo's first row, then Ada's, and drops Bo's duplicate. The two-line note stays in one field. A header-only file returns just the header.
>
> I chose an in-memory set for small files. It avoids a temporary database but uses more memory as unique rows accumulate. A disk-backed SQLite index would suit larger files.
>
> **Awaiting your approval.** Do you approve csv-v1, or what would you like changed?

In a real run, attach the build and evidence. Only after an explicit reply should the Lead record `approve` or `reject` with the current `revision`, `cycle` and a `user_ref` pointing to that reply. Include requested changes in `feedback` on rejection. Silence leaves the project open.
