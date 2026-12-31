# Local project ledger

Use this optional helper for durable handoffs. Python 3.9 or later suffices. It stores a local checkpoint, validates transitions and computes the earliest ETA. The host still runs the models, tests, builds and timers. The Lead verifies the origin of every result and user reply. The ledger trusts the supplied IDs, observations and references.

## Commands

Run from a separate writable workspace. Replace `/path/to/skill` with the installed skill folder. Create a new project once.

```sh
python /path/to/skill/scripts/genstack.py init . "Audio Trimmer" "Build a web app that lets me trim audio on a waveform, preview the clip, and export it as a WAV."
python /path/to/skill/scripts/genstack.py show "Audio Trimmer"
python /path/to/skill/scripts/genstack.py apply "Audio Trimmer" 0 --file events.json
```

`events.json` is one UTF-8 JSON object or a list of events. Omit `--file` to pipe JSON to stdin. The number after the project is the latest `version` from `show`. Each successful batch increments it once. A collision, stale version or invalid event leaves the existing checkpoint intact. Resume with `show` rather than reinitializing.

```json
[
  {"op":"plan","roadmap":"Load audio, draw the waveform and use the same selection for playback and WAV export.","goals":{"overall":"Select 1 to 3 seconds of a recording. The preview and exported WAV contain the same two seconds.","selection":"Dragging either edge updates the preview range.","export":"Reopen the WAV and check that it contains only the selected audio."}},
  {"op":"assign","id":"selection","goal":"Draw the waveform and let the user drag the start and end of a clip.","worker":"W1","soft":"S1","eta_s":180}
]
```

## Events

Only the Lead writes. Use unique task IDs and fresh, distinct role IDs across the entire project. Reserve `lead` for the actual Lead. Use an artifact path plus a version or digest for `revision`. Each outcome needs concise evidence and a reproducible pointer. Keep sensitive values and long transcripts out.

| op | Required fields or action |
| --- | --- |
| plan | `roadmap`, `goals` with `overall` and one or more named subsystem checks. Preserve earlier user constraints. |
| assign | `id`, `goal`, `worker`, `soft`, `eta_s`. Attempt starts at 1. |
| submit | `id`, `attempt`, `by` (worker ID), `revision`, `evidence`, `eta_s` for Soft. |
| review | `id`, `attempt`, `by` (current reviewer), `revision`, `evidence`, `verdict`. See below. |
| continue | After Hard uncertainty, send `id`, `attempt`, `reason` and `eta_s`. Include a changed approach. |
| replace | Same fields plus fresh `worker` and `soft`. Stop the prior writer first. |
| eta | `id`, `attempt`, `eta_s`. Use positive whole seconds remaining for the next actor. |
| decision | `question`, `choice`, `alternatives`, `why` as text. Include trade-offs and evidence. |
| build | After all component passes, record `by` equal to `lead`, `revision` and `evidence` of actual assembly and a user workflow check. Rebuilding discards any active integration assignment. |
| integrate | Same fields as assign. A new pair tests the exact Lead revision. |
| replan | `reason`. Stop outdated assignments first. Clears active tasks and build, keeps history and decisions. A newly discovered defect while waiting for approval also starts a new cycle and withdraws the prior candidate. Replan from the preserved baseline and changes. |
| pause / resume | Pause takes `reason`. Resume restores the previous phase. Reconcile estimates before waiting again. |
| approve / reject | Separate single event with `cycle`, `revision` and `user_ref` for the actual user's reply. Include `feedback` if supplied. Rejection reopens planning. |

- `PASS` on integration also requires `checks`, an object containing passing evidence for every goal, with exactly the same keys. It leads to `awaiting_approval`. Stop wakes and present the verified revision.
- `FAIL` needs `eta_s` for the repair. Failure, continuation and replacement increment `attempt`. An integration failure in the deliverable requires the Lead to fix and rebuild or replan. Only repair of the test itself can keep the identical build.
- Soft `UNDECIDED` needs a fresh `hard` ID and `eta_s`. Hard `UNDECIDED` calls for immediate Lead action.
- `next_wake_utc` is a deadline, never a receipt. Check `next_action` and `phase` first. A past deadline calls for reconciliation now.

Keep `.genstack/state.json` private. It contains the original target, decisions, feedback and history. The printed summary also contains the baseline, project path, evidence and feedback. Redact it before sharing. After an interrupted write, confirm no writer remains and preserve any temporary files before moving a stale `state.lock` or `state.tmp` aside.
