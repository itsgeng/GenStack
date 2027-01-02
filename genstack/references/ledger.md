# Local project ledger

Use Python 3.9+ in a writable local workspace. The ledger records the thread binding, validates transitions and computes the earliest ETA. The host opens threads and runs agents, builds, tests and timers. The launcher and Orchestrator must verify actual thread metadata and the origin of replies. The CLI compares identities supplied by the host. It cannot independently authenticate them.

## Reserve and bind once

In the **requesting thread**, reserve the project. Replace `/path/to/skill` with the installed folder. Run from an existing parent directory.

```sh
python /path/to/skill/scripts/genstack.py init . "Audio Trimmer" "Build a web app that lets me trim audio on a waveform, preview the clip, and export it as a WAV."
```

This records the requester as `launcher_id` at version `0`. The `launching` phase accepts no work. Open the [new visible Orchestrator thread](codex.md) and include the absolute project path in its handoff. After verifying the new thread, run these commands **inside the Orchestrator thread** from the same parent.

```sh
python /path/to/skill/scripts/genstack.py show "Audio Trimmer"
python /path/to/skill/scripts/genstack.py bind "Audio Trimmer" 0
python /path/to/skill/scripts/genstack.py apply "Audio Trimmer" 1 --file events.json
```

`bind` stores the new `thread_id`, opens planning and creates the dashboard. Start the [Light helper](dashboard.md) immediately. Use the committed version from the latest receipt for each additional event. Binding the launcher, rebinding a project or writing from another thread fails. The CLI reads `CODEX_THREAD_ID`. Only if the host omits it, pass the verified ID via `--launcher-id` to `init` and `--thread-id` to subsequent writes. Never set a fabricated identity. Use `show` for read-only inspection from either thread.

## Read installed updates

The CLI includes `skill_revision` in JSON receipts. It fingerprints the installed skill, reference files, Python helpers, agent metadata and dashboard template by path and content. It is independent of the checkpoint `version` and build `revision`. Never copy it into the ledger. Compare with the revision the Orchestrator has actually loaded.

```sh
python /path/to/skill/scripts/genstack.py refresh
python /path/to/skill/scripts/genstack.py refresh --known REV
python /path/to/skill/scripts/genstack.py show "Audio Trimmer" --compact --known-skill REV
python /path/to/skill/scripts/genstack.py wake "Audio Trimmer" --known-skill REV
```

Replace `REV` with that revision or `unknown`. The first command always returns the current instructions without opening any project. The others return `reload: false` when unchanged or `reload: true` with `instructions` containing `SKILL.md` and `references/codex.md`. Follow the [Orchestrator procedure](codex.md#automatic-reload-in-the-bound-thread) to apply changes and confirm receipt. These reads never write or migrate a checkpoint, run a timer or send messages. A regular receipt with `skill_error` still reports the operation's result.

## Compact updates

`apply` confirms the saved checkpoint under the writer lock and prints a compact receipt with version, phase, cycle, counts, touched tasks, required decisions and wake status. It lists up to eight changes and eight decisions, with counts for larger batches. Check the receipt after each write. Do not print the full checkpoint after every assignment.

- `show PROJECT --compact` restores routing and progress after an interruption.
- `show PROJECT --task ID` reads one active task with its evidence.
- `show PROJECT` reads the full current state for recovery and sign-off. `apply PROJECT VERSION --full` retains the earlier output format for callers that need it. The complete event history remains on disk.
- `wake PROJECT` returns the host action for the earliest outstanding ETA. Add `--leaving` before ending a turn with active work.

## Record work

`events.json` is one UTF-8 JSON object or a list of events. Omit `--file` to pipe JSON to stdin. The number after the project is the latest committed `version`. Each successful batch increments it once. A collision, stale version or invalid event leaves the existing checkpoint intact. Resume with `show` rather than reinitializing.

```json
[
  {"op":"plan","milestones":["Selection","Playback","Export","Verification"],"roadmap":"Load audio, draw the waveform and use the same selection for playback and WAV export.","goals":{"overall":"Select 1 to 3 seconds of a recording. The preview and exported WAV contain the same two seconds.","selection":"Dragging either edge updates the preview range.","export":"Reopen the WAV and check that it contains only the selected audio."},"acceptance":{"overall":{"method":"exercise","reject":"The WAV includes audio outside the preview."},"selection":{"method":"exercise","reject":"The handles and preview disagree after a drag."},"export":"technical"}},
  {"op":"assign","id":"selection","goal":"Draw the waveform and let the user drag the start and end of a clip.","worker":"W1","effort":"xhigh","soft":"S1","eta_s":180,"depends_on":[],"goal_refs":["selection"],"inputs":"recording@1","checks":"drag-both-edges@1"}
]
```

## Events

Only the Orchestrator writes. Use unique task IDs and fresh, distinct role IDs across the entire project. Reserve `orchestrator` and the older `lead` identifier for the Orchestrator. Use an artifact path plus a version or digest for `revision`. Each outcome needs concise evidence and a reproducible pointer. Keep sensitive values and long transcripts out.

| op | Required fields or action |
| --- | --- |
| plan | `roadmap`, `goals` with `overall` and one or more named subsystem checks. Classify every goal in `acceptance` and cover previous user feedback in `retest` as described below. Preserve earlier user constraints. Optionally include `milestones` as ordered, short labels. The first becomes current. Optional `max_attempts` (1–6, default 6) persists across replans. |
| milestone | Set `step` to the zero-based index of the current milestone. Update this when the roadmap advances or backtracks. |
| dashboard | [Register the Light setup agent](dashboard.md) with `agent` and `status` set to `starting`, `ready` or `error`. The page is created automatically on bind. |
| assign | `id`, `goal`, `worker`, `soft`, `eta_s`. Include the worker’s `effort` (`high` by default, `xhigh` or `max`). Attempt starts at 1. Include the four component fields below to support selective rework. |
| submit | `id`, `attempt`, `by` (worker ID), `revision`, `evidence`, `eta_s` for Soft. |
| review | `id`, `attempt`, `by` (current reviewer), `revision`, `evidence`, `verdict`. See below. |
| continue | After Hard uncertainty, send `id`, `attempt`, `reason` and `eta_s`. Include a changed approach. |
| replace | Same fields plus fresh `worker` and `soft`. Stop the prior writer first. Set `effort` to change the level on replacement, otherwise it is inherited. |
| eta | `id`, `attempt`, `eta_s`. Use positive whole seconds remaining for the next actor. |
| decision | `question`, `choice`, `alternatives`, `why` as text. Include trade-offs and evidence. |
| build | After all component passes, record `by` equal to `orchestrator`, `revision` and `evidence` of actual assembly and a user workflow check. For a local artifact supply both project-relative `file` and lowercase `sha256`. The CLI checks the bytes at build, at the start of final review, before presentation and at approval. Rebuilding discards active integration. A failed integration cannot reset its attempts by declaring the same build again. |
| integrate | Same basic fields as assign, without component reuse metadata. A new pair tests the exact build. |
| challenge | After a provisional integration pass, assign a fresh final reviewer using the integration task’s `id`, `attempt` and `revision`, a new agent ID in `by`, `effort` and `eta_s`. |
| replan | `reason`. Stop outdated assignments first. Withdraws the build, keeps history and decisions. Supply `changed` to scope the revision. A newly discovered defect while waiting for approval also starts a new cycle and withdraws the prior candidate. Replan from the preserved baseline and changes. |
| pause / resume | Pause takes `reason`. Verify and record cancellation of any timer before resuming the previous phase. Reconcile estimates before waiting again. |
| approve / reject | Separate single event with `cycle`, `revision` and `user_ref` for the actual user's reply. Include `feedback` if supplied. Rejection reopens planning and accepts optional `changed` IDs. |
| wake | Record a verified host timer, cancellation or unavailable scheduler as an isolated event. See below. |

- An integration `PASS` requires `checks` for every goal and requests an independent final review. Only the final `PASS` moves a new plan to `awaiting_approval`.
- `FAIL` needs `eta_s` for the repair. An ordinary repair, continuation or replacement increments `attempt`. A guard may instead stop that branch for an Orchestrator decision. An integration failure in the deliverable requires the Orchestrator to fix and rebuild or replan. Only repair of the test itself can keep the identical build.
- Soft `UNDECIDED` needs a fresh `hard` ID, `eta_s` and `hard_effort` (`high` by default, `xhigh` or `max`). Hard `UNDECIDED` calls for immediate Orchestrator action.
- `next_wake_utc` is a deadline, never a receipt. Check `next_action` and `phase` first. A past deadline calls for reconciliation now.

## Independent final review

Every new plan needs `acceptance` with exactly the goal names. Use separate goals for distinct conditions the user cares about. For `overall` and each direct outcome, specify `method` (`visual`, `listening`, `exercise` or `inspection`) and `reject`, a concrete failure condition. Use `"technical"` only for supporting checks such as dimensions, duration or file integrity. When prior rejections include feedback, map each such cycle to the direct goals that retest its concerns, e.g. `"retest":{"1":["selection"],"2":["overall","selection"]}`. Keep these mappings on later replans.

1. On the integration worker’s `submit` include `observations` for every direct goal. Each needs `method` matching the plan, `source` identifying what was inspected, `observed` and `verdict`. Use PASS, FAIL or UNDECIDED. A negative or unresolved observation blocks a pass on that attempt.
2. The integration reviewer inspects independently. For a `review` with `verdict="PASS"`, give `checks` covering every goal. Each direct check has the same fields plus `challenge` describing what the reviewer actually tried to expose a defect. Each technical check needs `{"verdict":"PASS","observed":"…"}`. State specific results, including any limitation. A missing or contradictory result calls for FAIL or UNDECIDED.
3. When the receipt says `challenge`, keep working. Dispatch a new independent reviewer immediately and record the `challenge` event. The task uses the Hard review slot and a fresh ETA. Supply the build, user requirements, previous complaints and test criteria. Hold back other reviewers’ conclusions. Ask the reviewer to judge the entire result first and then try to disprove each direct goal under a different condition. Capture their findings before comparing reports.
4. Use `review` again with the final reviewer’s ID and the same revision and attempt. A final PASS needs `checks` for the direct goals only. Each requires a different challenge and the reviewer’s own observation. Compare the results with the real artifact. The ledger validates coverage, declared methods, roles and verdicts. It cannot establish the truth of a judgment or detect a paraphrased report.
5. A final FAIL with `evidence` requests `rebuild`. At the plan’s `max_attempts` limit for failed builds it requests `replan` instead. No `eta_s` is needed for this decision. Repair the assembly or replan affected components. Rebuild under a changed revision and repeat both reviews with fresh agents. Keep each defect as a regression case. Replanning requires a substantive change, and never clears the record of rejected builds. UNDECIDED returns to the Orchestrator for another test, subject to retry limits. Never end the run just because an integration check passed.

See the complete simulated event sequence in `examples/events.json` in the source package. For a recorded project, look under the integration task for `observations`, `first_review` and `final_checks`. Earlier active plans and saved handoffs keep their original receipt format. New `plan` events use this protocol. To apply it to a live legacy project, the bound Orchestrator must first withdraw any pending candidate, preserve the original work and replan.

## Selective rework

On a component assignment, record all four fields together. Use `depends_on` for direct passed component IDs, including `[]` for a root. Use `goal_refs` for the applicable subsystem keys. The overall goal is checked automatically. Use `inputs` and `checks` for precise, versioned descriptions of inputs and acceptance tests. The ledger captures the upstream revisions and binds the criteria to that assignment.

For example, a waveform renderer depends on an audio decoder. A keyboard shortcut uses independent inputs. If the decoder changes, stop obsolete work and send `{"op":"replan","reason":"Decoder now accepts stereo","changed":["decode"]}`. On an explicit rejection, attach `changed` to the separate `reject` event instead. If impact is unknown, omit `changed` to start over.

Before reusing the keyboard result, verify its artifact and inputs against the original evidence. Include the following field in the next `plan` alongside its roadmap and goals.

```json
{"reuse":{"keys":{"revision":"keys-v2","inputs":"keymap@3","checks":"keyboard@1","evidence":"Compared the file and input digests with the approved test fixture."}}}
```

A component survives only with an explicit matching attestation, unchanged criteria and all dependencies retained. Missing dependency records force full rework. The CLI compares the supplied identifiers. The Orchestrator must inspect the actual artifacts. Check `rework.kept` and `rework.pending` via `show`. For each pending component, assign a new ID and pair with `replaces` set to its previous ID. Include all four dependency, goal, input and check fields on the new assignment. Replace the decoder first, then reference its new passed ID from the renderer’s `depends_on`. Pending work blocks assembly. Always rebuild and get a fresh pair to verify the exact result.

## Retry decisions

A failed submission requires a changed revision or fresh test evidence. Repeating a failed finding or worker evidence with the same pair, two inconclusive Hard reviews, or three unsuccessful attempts sends the task to the Orchestrator with `retry_action=replace`. Stop the current pair. Use a new pair and a concrete, different test or approach in `reason`. At the task limit, `retry_action=replan` blocks further retries with that task ID. Continue unrelated work and replan the blocked component only if a new approach exists. Otherwise pause with a reason. Never turn a limit into a pass.

## Host wake receipts

Check [the host actions](codex.md#wake-procedure) after dispatch or changes. The CLI computes when to wake. Only the host can arm or cancel the timer. Use the actual host results, never the sample values, and send one `wake` event per write.

- `scheduled` needs `id`, `thread_id`, `cycle`, `due_utc` from `wake PROJECT` and the verified host `scheduled_utc`. Include the UTC offset. The next run must be in the future and within one minute of the current ETA. Use the existing ID to retime it.
- `cancelled` needs the recorded `id` and `thread_id` after confirming removal. A stopped project with an outstanding timer keeps reporting `cancel` until the receipt is reconciled.
- `unavailable` needs `thread_id`, `cycle`, `due_utc` and a short `reason` after any prior timer is resolved. Use a bounded active wait. A changed ETA reopens scheduling.

## Approval and older checkpoints

Read `show` after the final PASS. Before presenting the candidate, compare `thread_id`, `revision`, `build.revision`, `checks` and the actual artifact with the integration evidence. Record the user's reply in a separate `apply` using the latest version. Copy the cycle and revision exactly. Replace the example reference with the actual reply reference.

```json
{"op":"reject","cycle":1,"revision":"audio-v1","user_ref":"reply-42","feedback":"Keep the selection when zooming."}
```

Use `approve` only for an explicit approval. Verify `show` reports `approved`. A rejection clears the candidate and increments the cycle. Keep the bound thread, baseline, feedback, decisions and history. Rebuild and repeat independent review before asking again.

- **Role names.** The `lead` field still holds the reserved thread title. The internal task phase `lead` means the Orchestrator must decide. Older titles and `"by":"lead"` build events still work. If an older project assigned `orchestrator` to a worker or reviewer, keep using `"by":"lead"` for builds in that project.
- **Older SHA-256 handoffs.** `show` reads compatible pending and closed records without writing. It matches the Orchestrator, approval digest, build and integration receipts. The digest becomes the revision. Shared evidence stays labeled as shared. Inspect it against each goal before accepting sign-off. The CLI also rehashes the local file before a new approval. A changed file requires a fresh build and review.
- **Older unbound ledgers.** Verify the original launcher and a distinct visible Orchestrator before running `bind PROJECT VERSION --launcher-id ORIGINAL_ID` from that Orchestrator. Never initialize over an existing project.
- **Upgrade.** A successful first write backs up the original bytes in `.genstack/state.v<VERSION>.bak`. To upgrade separately, use `migrate PROJECT VERSION` from the verified Orchestrator, then read `show` for the new version. A current checkpoint needs no migration. If receipts conflict or evidence is missing, preserve the original, recover verifiable records or rerun the affected checks. Never fill gaps with a guessed approval.

Keep the entire `.genstack/` directory private. It contains the original target, decisions, feedback and history. The printed summary also contains the baseline, project path, evidence and feedback. Redact it before sharing. After an interrupted write, confirm no writer remains and preserve any temporary files before moving a stale `state.lock` or `state.tmp` aside.
