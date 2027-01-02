"""Local GenStack ledger. Python 3.9+, standard library only."""
import argparse
import hashlib
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# The standalone CLI and the offline builder both load these bundled helpers.
if __package__:
    from . import acceptance, retries, rework, wakes
else:
    import acceptance
    import retries
    import rework
    import wakes


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def skill_status(known=None):
    """Compare the installed package with the instructions actually read in this thread."""
    root = Path(__file__).resolve().parents[1]
    core = ("SKILL.md", "references/codex.md")
    paths = set(core) | {"references/ledger.md", "references/dashboard.md"}
    for pattern in ("references/*.md", "scripts/*.py", "agents/*.yaml", "assets/*.html"):
        paths.update(path.relative_to(root).as_posix() for path in root.glob(pattern))
    digest = hashlib.sha256()
    instructions = {}
    for name in sorted(paths):
        data = (root / name).read_bytes()
        digest.update(name.encode("utf-8") + b"\0" + hashlib.sha256(data).digest())
        if name in core:
            instructions[name] = data.decode("utf-8-sig")
            require(instructions[name].strip(), f"Empty skill instructions in {name}")
    revision = digest.hexdigest()
    result = {"skill_revision": revision}
    if known is not None:
        result["reload"] = known != revision
        if result["reload"]:
            result["instructions"] = instructions
    return result


def string(obj, key):
    value = obj.get(key)
    require(isinstance(value, str) and value.strip(), f"Missing text for {key}")
    return value


def fields(obj, *keys):
    return {key: string(obj, key) for key in keys}


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def deadline(event, at):
    seconds = event.get("eta_s")
    require(type(seconds) is int and seconds > 0, "Give a positive integer eta_s")
    return (at + timedelta(seconds=seconds)).isoformat()


def orchestrator_ids(state):
    """Keep the original thread title and any IDs assigned before the role rename."""
    title = string(state, "lead")
    current = state["name"] + " | Orchestrator"
    reserved = {"lead", title.strip().casefold(), (state["name"] + " | Lead Agent").casefold()}
    if title == current:
        reserved.add("orchestrator")
    elif state.get("thread_id"):
        # Older runs may already have a worker or thread named orchestrator.
        reserved.update({"orchestrator", current.casefold()}.difference(state["used"]))
    return reserved


def fresh(state, event, *roles):
    ids = fields(event, *roles)
    reserved = orchestrator_ids(state)
    for name in ids.values():
        key = name.strip().casefold()
        require(key not in state["used"] and key not in reserved,
                "Use a fresh, distinct agent ID for " + name)
        state["used"].append(key)
    return ids


def actor(supplied):
    current = os.environ.get("CODEX_THREAD_ID")
    require(not (current and supplied and current != supplied), "Thread ID conflicts with the host")
    return string({"thread_id": current or supplied}, "thread_id").strip()


def create(name, baseline, launcher):
    require(name == name.strip() and name and not name.endswith(".")
            and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            and not re.fullmatch(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", name),
            "Give a short, safe project name without a path")
    require(baseline.strip() and baseline.strip() != "[Target Baseline]", "Provide a target")
    state = dict(name=name, lead=name + " | Orchestrator", baseline=baseline,
                 schema_version=2, launcher_id=launcher, thread_id=None,
                 phase="launching", cycle=1, version=0, tasks={}, decisions=[],
                 feedback=[], task_ids=[], history=[])
    state["used"] = sorted(orchestrator_ids(state))
    return state


def bind(state, thread_id, launcher=None):
    require(not state.get("thread_id"), "This project already has an Orchestrator thread")
    if state.get("launcher_id"):
        require(not launcher or launcher == state["launcher_id"], "Wrong launcher")
        launcher = state["launcher_id"]
    require(launcher and launcher.strip(), "Provide the original --launcher-id for this older project")
    launcher = launcher.strip()
    fresh(state, dict(launcher=launcher, thread=thread_id), "launcher", "thread")
    state.update(launcher_id=launcher, thread_id=thread_id)
    state.setdefault("dashboard", dict(agent=None, effort="low", status="pending"))
    if state["phase"] == "launching":
        state["phase"] = "planning"
    return dict(op="bind", launcher_id=launcher, thread_id=thread_id)


def consistent(obj, key, value):
    require(obj.setdefault(key, value) == value, "Conflicting checkpoint field: " + key)


def is_pass(text, role=""):
    prefix = {"worker": r"(?:(?:Independent )?worker )?", "soft": r"(?:Soft )?", "": ""}[role]
    return isinstance(text, str) and re.match(prefix + r"PASS\b", text, re.I)


def check_receipts(state):
    """Validate the original handoff evidence, including after a format upgrade."""
    build, reply = state["build"], state["approval"]
    revision = string(build, "sha256")
    require(re.fullmatch("[0-9a-f]{64}", revision) and reply.get("sha256") == revision,
            "Build and approval digests must match")
    require(string(reply, "thread") == string(state, "thread_id"), "Wrong approval thread")
    phase = state.get("previous") if state["phase"] == "paused" else state["phase"]
    status = {"awaiting_approval": "pending", "approved": "approved"}.get(phase)
    require(status and reply.get("status") == status, "Inconsistent approval status")
    if status == "approved":
        string(reply, "at")
        string(reply, "user_ref" if "user_ref" in reply else "message")
    else:
        require(not any(reply.get(k) for k in ("at", "message", "user_ref")),
                "Pending checkpoint already contains a reply")
    string(build, "file")
    evidence = build.get("evidence")
    require(isinstance(evidence, list) and evidence and
            all(isinstance(e, str) and e.strip() for e in evidence) and
            all(is_pass(build.get(k)) for k in ("lead", "independent", "soft")),
            "Missing passing build evidence")
    for task in state["tasks"].values():
        if task["phase"] == "retired":
            continue
        notes = task.get("evidence")
        require(isinstance(notes, list) and notes and is_pass(notes[-1], "soft"),
                "Missing passing review evidence")
        if len(notes) >= 2:
            require(is_pass(notes[-2], "worker"), "Missing worker evidence")
        if task["integration"]:
            require(len(notes) >= 2 and revision in notes[-2] and task["finding"] == notes[-1],
                    "Missing integration and review receipts for this build")


def migrate_receipts(state):
    """Preserve shared evidence without inventing individual test results."""
    thread = string(state, "leadThread")
    revision = string(state["build"], "sha256")
    consistent(state, "thread_id", thread)
    consistent(state, "revision", revision)
    consistent(state["build"], "revision", revision)
    state["build"]["legacy_receipts"] = True
    for task in state["tasks"].values():
        if task["phase"] == "retired":
            continue
        require(task["phase"] in ("pass", "passed"), "Unfinished task in handoff")
        task["phase"] = "passed"
        if task["integration"]:
            notes = task.get("evidence")
            require(isinstance(notes, list) and notes, "Missing integration receipts")
            consistent(task, "revision", revision)
            consistent(task, "finding", notes[-1])
    shared = "Shared legacy verification for " + revision + " (build.evidence)"
    state.setdefault("checks", {goal: shared for goal in state["goals"]})
    state["used"].append(thread.casefold())
    state.pop("leadThread")
    for key in ("next", "nextWake"):
        state.pop(key, None)


def check_candidate(state):
    rework.check(state)
    revision = string(state, "revision")
    build = state["build"]
    goals, checks = state["goals"], state["checks"]
    require(isinstance(goals, dict) and "overall" in goals and len(goals) >= 2 and
            isinstance(checks, dict) and checks.keys() == goals.keys(), "Missing checks for planned goals")
    for goal in goals:
        string(goals, goal)
    require(string(build, "revision") == revision and build.get("evidence"), "Unverified or conflicting build")
    tasks = [t for t in state["tasks"].values() if t["phase"] != "retired"]
    integrations = [t for t in tasks if t["integration"]]
    require(len(tasks) > 1 and len(integrations) == 1 and all(t["phase"] == "passed" for t in tasks),
            "Expected passed components and one passed integration")
    test = integrations[0]
    acceptance.check_pass(state, test, checks)
    if "acceptance" in state:
        acceptance.check_build(state, build)
        acceptance.check_final(state, test)
        require(test["first_review"]["checks"] == checks, "Conflicting provisional checks")
    require(string(test, "revision") == revision and test.get("evidence") and string(test, "finding"),
            "Missing integration evidence for this revision")
    roles = [string(t, role).strip().casefold() for t in tasks
             for role in ("worker", "soft", "hard") if role != "hard" or role in t]
    if test.get("first_review", {}).get("stage") == "hard":
        roles.append(string(test["first_review"], "by").strip().casefold())
    reserved = orchestrator_ids(state)
    reserved.update(state[k].strip().casefold() for k in ("launcher_id", "thread_id") if state.get(k))
    require(len(roles) == len(set(roles)) and reserved.isdisjoint(roles),
            "Expected independent worker and reviewer IDs")
    if build.get("legacy_receipts"):
        require(string(build, "sha256") == revision, "Conflicting legacy digest")
        check_receipts(state)
    elif state["phase"] == "approved":
        string(state["approval"], "user_ref")
    else:
        require("approval" not in state, "Unexpected approval on a pending candidate")
    if "approval" in state:
        reply = state["approval"]
        require(reply.get("revision", revision) == revision and
                reply.get("cycle", state["cycle"]) == state["cycle"] and
                reply.get("thread", state.get("thread_id")) == state.get("thread_id"),
                "Approval receipt does not match the candidate")


def load_checkpoint(raw):
    state = json.loads(raw.decode("utf-8-sig"))
    require(isinstance(state, dict) and state.get("schema_version", 1) in (1, 2),
            "Unrecognized checkpoint schema")
    for key, minimum in (("cycle", 1), ("version", 0)):
        require(type(state.get(key)) is int and state[key] >= minimum, "Invalid " + key)
    require(isinstance(state.get("tasks"), dict) and
            all(isinstance(state.get(k), list) for k in ("history", "decisions", "feedback", "used", "task_ids")),
            "Incomplete checkpoint")
    legacy = state.get("schema_version", 1) == 1
    if legacy:
        if "leadThread" in state or "sha256" in state.get("build", {}):
            require(state["phase"] in ("awaiting_approval", "approved"), "Unsupported legacy handoff phase")
            migrate_receipts(state)
        state["schema_version"] = 2
    if state.get("launcher_id") and state.get("thread_id"):
        require(string(state, "launcher_id").strip().casefold() != string(state, "thread_id").strip().casefold(),
                "The Orchestrator needs a different thread from the launcher")
    if state["phase"] in ("awaiting_approval", "approved") or state.get("previous") == "awaiting_approval":
        check_candidate(state)
        acceptance.check_saved(state)
    return state, legacy


def verify_file(folder, build):
    if "sha256" not in build and "file" not in build:
        return
    require(re.fullmatch("[0-9a-f]{64}", string(build, "sha256")), "Invalid SHA-256 digest")
    artifact = Path(string(build, "file"))
    require(not artifact.is_absolute(), "Give a project-relative artifact path")
    path = (folder / artifact).resolve()
    require(path.is_relative_to(folder.resolve()) and path.is_file(), "Missing local build for approval")
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(block)
    require(digest.hexdigest() == build["sha256"], "The build changed since verification")


def effort(event, key="effort", default="high"):
    value = event.get(key, default)
    require(value in ("high", "xhigh", "max"), f"Use high, xhigh or max for {key}")
    return value


def apply(state, event, at):
    """Mutate a private working copy. The CLI commits only complete batches."""
    require(isinstance(event, dict), "Each event must be an object")
    op = string(event, "op")
    phase = state["phase"]
    tasks = state["tasks"]
    if op == "wake":
        wakes.record(state, event, at)
        return
    require(phase != "approved", "This revision is closed")
    if phase == "paused":
        require(op == "resume", "Resume before updating a paused run")
        require(not state.get("heartbeat"), "Confirm the paused timer's cancellation before resuming")
        state["phase"] = state.pop("previous")
        state.pop("blocker")
        return
    if op == "dashboard":
        status = string(event, "status")
        require(status in ("starting", "ready", "error"), "Invalid dashboard status")
        require(event.get("effort", "low") == "low", "Use Light reasoning for the dashboard")
        agent = string(event, "agent")
        if state.get("dashboard", {}).get("agent") != agent:
            fresh(state, event, "agent")
        state["dashboard"] = dict(agent=agent, effort="low", status=status)
        return
    if op == "pause":
        state.update(previous=phase, phase="paused", blocker=string(event, "reason"))
        return
    if op == "decision":
        record = fields(event, "question", "choice", "alternatives", "why")
        state["decisions"].append(dict(record, cycle=state["cycle"]))
        return
    if op == "replan" and phase in ("working", "awaiting_approval"):
        state["change"] = string(event, "reason")
        rework.withdraw(state, event)
        if phase == "awaiting_approval":
            state["cycle"] += 1
        return
    if phase == "awaiting_approval":
        require(op in ("approve", "reject"), "Awaiting explicit user feedback")
        require(string(event, "revision") == state["revision"]
                and type(event.get("cycle")) is int and event["cycle"] == state["cycle"], "Wrong revision or cycle")
        reply = fields(event, "user_ref", "revision")
        if op == "approve":
            receipt = state.setdefault("approval", {})
            receipt.update(reply, status="approved", cycle=state["cycle"], at=at.isoformat(),
                           thread=state["thread_id"])
            state["phase"] = "approved"
            return
        state["feedback"].append(dict(reply, cycle=state["cycle"],
                                      feedback=event.get("feedback", "")))
        state["cycle"] += 1
        rework.withdraw(state, event)
        return
    if op == "plan":
        require(phase == "planning", "Use replan to reopen an active plan")
        goals = event.get("goals")
        require(isinstance(goals, dict) and "overall" in goals and len(goals) >= 2,
                "Include an overall goal and the subsystem goals")
        for key in goals:
            require(key.strip(), "Provide named goals")
            string(goals, key)
        if "milestones" in event:
            steps = event["milestones"]
            require(isinstance(steps, list) and steps and all(isinstance(m, str) and m.strip() for m in steps),
                    "Give ordered milestone names")
            state.update(milestones=steps, step=0)
        acceptance.validate_plan(goals, event.get("acceptance"), state["feedback"], event.get("retest", {}))
        state["acceptance"] = event["acceptance"]
        state["retest"] = event.get("retest", {})
        state.pop("final_failures", None)
        state["max_attempts"] = retries.limit(event, state)
        rework.plan(state, event)
        state.update(phase="working", goals=goals, roadmap=string(event, "roadmap"))
        return
    require(phase == "working", "Record a plan first")
    if op == "milestone":
        step = event.get("step")
        require(type(step) is int and 0 <= step < len(state.get("milestones", [])),
                "Choose a zero-based step from the current plan")
        state["step"] = step
        return
    if op == "build":
        rework.check(state)
        author = string(event, "by")
        require(author in ("orchestrator", "lead"), "The Orchestrator must assemble and check the build")
        require(author in orchestrator_ids(state),
                "This project already assigned that ID. Use 'lead' for the Orchestrator build.")
        parts = {k: t for k, t in tasks.items() if not t["integration"]}
        require(parts and all(t["phase"] == "passed" for t in parts.values()),
                "All component tasks must pass before assembly")
        require(state.get("final_failures", 0) < retries.limit({}, state),
                "Final review limit reached. Replan with a different approach or pause")
        acceptance.check_build(state, event)
        previous = state.get("build", {})
        if any(t["integration"] and (t.get("retry") or t.get("attempt", 1) > 1
                                    or t["phase"] == "lead") for t in tasks.values()):
            require(event.get("revision") != previous.get("revision") and
                    (not previous.get("sha256") or
                     (event.get("sha256") and event["sha256"] != previous["sha256"])),
                    "A failed integration needs a changed build or a new test on the existing pair")
        state["build"] = fields(event, "revision", "evidence")
        if "file" in event or "sha256" in event:
            state["build"].update(fields(event, "file", "sha256"))
        state["tasks"] = parts
        return
    key = string(event, "id")
    if op in ("assign", "integrate"):
        require(key not in state["task_ids"], "Task ID already used")
        require(not any(t["integration"] for t in tasks.values()),
                "Replan before adding work during integration")
        if op == "integrate":
            require("build" in state, "Record a verified Orchestrator build first")
        else:
            require("build" not in state, "Use replan before changing the assembled work")
        tasks[key] = dict(goal=string(event, "goal"), phase="worker",
                          attempt=1, integration=op == "integrate", effort=effort(event),
                          eta=deadline(event, at), **fresh(state, event, "worker", "soft"))
        rework.assign(state, event)
        state["task_ids"].append(key)
        return
    require(key in tasks, "No such active task")
    task = tasks[key]
    stage = task["phase"]
    require(stage != "passed" and type(event.get("attempt")) is int
            and event["attempt"] == task["attempt"],
            "Passed task or stale attempt")
    if op == "eta":
        require(stage != "lead", "Orchestrator action is due now")
        task["eta"] = deadline(event, at)
        return
    if op == "challenge":
        require(task["integration"] and task.get("retry_action") == "challenge" and stage == "lead",
                "Finish the independent integration checks before the final review")
        require(string(event, "revision") == task["revision"] == state["build"]["revision"],
                "Challenge the exact provisional revision")
        task.update(phase="hard", hard=fresh(state, event, "by")["by"],
                    hard_effort=effort(event), eta=deadline(event, at))
        del task["retry_action"]
        return
    if op in ("replace", "continue"):
        require(task.get("retry_action") not in ("rebuild", "challenge"),
                "Follow the pending final review or rebuild action")
        require(op == "replace" or stage == "lead", "Continue only after escalation")
        retries.restart(state, task, event)
        if op == "replace":
            task.update(fresh(state, event, "worker", "soft"))
            task["effort"] = effort(event, default=task.get("effort", "high"))
        else:
            require(event.get("effort", task.get("effort", "high")) == task.get("effort", "high"),
                    "Replace the pair to change reasoning effort")
        task.update(phase="worker", attempt=task["attempt"] + 1,
                    next_step=string(event, "reason"), eta=deadline(event, at))
        task.pop("hard", None)
        task.pop("hard_effort", None)
        task.pop("first_review", None)
        task.pop("observations", None)
        return
    require(stage != "lead", "The Orchestrator must choose continue or replace")
    require(string(event, "by") == task[stage], "Wrong agent for this stage")
    if op == "submit":
        require(stage == "worker", "Awaiting a reviewer")
        retries.submission(task, event)
        if task["integration"]:
            require(string(event, "revision") == state["build"]["revision"],
                    "Verify the exact Orchestrator build")
            if "acceptance" in state:
                acceptance.observations(state["acceptance"], event.get("observations"))
                task["observations"] = event["observations"]
        task.update(phase="soft", eta=deadline(event, at),
                    **fields(event, "revision", "evidence"))
        return
    require(op == "review" and stage in ("soft", "hard"), "Wrong stage or event")
    require(string(event, "revision") == task["revision"], "Review the current revision")
    verdict = string(event, "verdict")
    task.update(finding=string(event, "evidence"), verdict=verdict, reviewed_by=stage)
    if verdict == "FAIL" and "first_review" in task:
        acceptance.reject_build(state, task)
        return
    if verdict == "FAIL" or (stage == "hard" and verdict == "UNDECIDED"):
        if retries.escalate(state, task):
            return
    if verdict == "PASS":
        if task["integration"]:
            checks = event.get("checks")
            if "first_review" in task:
                task["final_checks"] = checks
                checks = task["first_review"]["checks"]
                acceptance.check_pass(state, task, checks)
                acceptance.check_final(state, task)
            else:
                acceptance.check_pass(state, task, checks)
                if "acceptance" in state:
                    task["first_review"] = dict(stage=stage, by=task[stage], verdict=verdict,
                                                effort=task.get("hard_effort", "low"), checks=checks,
                                                evidence=task["finding"], attempt=task["attempt"],
                                                revision=task["revision"])
                    task.update(phase="lead", retry_action="challenge", eta=None)
                    task.pop("hard", None)
                    task.pop("hard_effort", None)
                    return
            state.update(phase="awaiting_approval", revision=task["revision"], checks=checks)
        task.update(phase="passed", eta=None)
    elif verdict == "FAIL":
        task.update(phase="worker", attempt=task["attempt"] + 1, eta=deadline(event, at))
        task.pop("hard", None)
        task.pop("hard_effort", None)
    elif verdict == "UNDECIDED":
        if stage == "soft":
            task.update(phase="hard", eta=deadline(event, at), hard_effort=effort(event, "hard_effort"),
                        **fresh(state, event, "hard"))
        else:
            task.update(phase="lead", eta=None)
    else:
        raise ValueError("Expected PASS, FAIL or UNDECIDED")


def routing(state):
    wake = wakes.plan(state, now())
    result = dict(version=state["version"], cycle=state["cycle"], phase=state["phase"],
                  next_wake_utc=wake["due_utc"], wake=wake)
    if not state.get("thread_id"):
        result["next_action"] = "Bind the verified Orchestrator thread before any work"
    elif state["phase"] == "working":
        tasks = state["tasks"].values()
        actions = [t.get("retry_action") for t in tasks if t["phase"] == "lead"]
        if "challenge" in actions:
            result["next_action"] = "Assign a fresh final reviewer now using challenge"
        elif "rebuild" in actions:
            result["next_action"] = "Repair affected work, rebuild and repeat independent review"
        elif "replan" in actions:
            result["next_action"] = "The Orchestrator must replan the blocked work or pause it"
        elif "replace" in actions:
            result["next_action"] = "The Orchestrator must replace the stuck pair with a new approach"
        elif actions:
            result["next_action"] = "The Orchestrator chooses continue or replace now"
        elif state.get("rework", {}).get("pending"):
            result["next_action"] = "Assign pending replacements as dependencies pass"
        elif not wake["due_utc"]:
            result["next_action"] = ("Assign the integration pair" if "build" in state else
                                     "The Orchestrator assembles and checks the build" if tasks else
                                     "Assign the first pair")
    return result


def summary(state):
    visible = {k: v for k, v in state.items() if k not in ("used", "task_ids", "history", "wake_requested")}
    visible.update(routing(state))
    return visible


def receipt(state, changed=False):
    """A bounded readback for routine dispatch. Evidence stays in the full ledger."""
    result = routing(state)
    tasks = state["tasks"]
    result["passed"] = sum(t["phase"] == "passed" for t in tasks.values())
    result["total"] = len(tasks)
    if changed:
        events = state["history"][-1]["events"]
        ids = dict.fromkeys(e["id"] for e in events if e["op"] in
                            ("assign", "integrate", "submit", "review", "continue", "replace", "eta"))
        result["changed"] = {k: tasks[k]["phase"] if k in tasks else "withdrawn"
                             for k in list(ids)[:8]}
        if len(ids) > 8:
            result["more"] = len(ids) - 8
    if "build" in state:
        result["revision"] = state["build"]["revision"]
    if state.get("blocker"):
        result["blocker"] = state["blocker"][:180]
    attention = {k: t.get("retry_action", "decide") for k, t in tasks.items() if t["phase"] == "lead"}
    if attention:
        result["attention"] = dict(list(attention.items())[:8])
        result["attention_count"] = len(attention)
    scope = state.get("rework")
    if scope:
        result["rework"] = dict(kept=len(scope["kept"]), pending=len(scope["pending"]),
                                next_ids=scope["pending"][:8])
    return result


def save(path, state):
    temp = path.with_suffix(".tmp")
    data = (json.dumps(state, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    handle = temp.open("xb")
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def render_dashboard(folder, state):
    """A failed projection must never undo a committed ledger event."""
    try:
        from dashboard import publish
        publish(folder, state, wake=wakes.plan(state, now()))
    except (OSError, ImportError, ValueError, KeyError, TypeError) as exc:
        print(f"Dashboard unavailable ({exc}). Checkpoint saved. Retry with dashboard PROJECT.",
              file=sys.stderr)
        return False
    return True


def read_events(source):
    raw = source.read_bytes() if source else sys.stdin.buffer.read()
    batch = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(batch, list):
        batch = [batch]
    require(batch, "Empty batch")
    if len(batch) > 1:
        require(not any(isinstance(e, dict) and e.get("op") in ("approve", "reject", "wake")
                        for e in batch), "Record each user reply or wake receipt separately")
    return batch


def backup_original(path, raw, version):
    backup = path.with_name(f"state.v{version}.bak")
    if backup.exists():
        require(backup.read_bytes() == raw, "Conflicting backup. Inspect " + str(backup))
        return
    with backup.open("xb") as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())


def update(path, args):
    batch = read_events(args.file) if args.cmd == "apply" else []
    thread = actor(args.thread_id)
    lock = path.with_suffix(".lock")
    lock.open("x").close()
    try:
        raw = path.read_bytes()
        state, legacy = load_checkpoint(raw)
        require(state["version"] == args.version, "Stale version. Run show first.")
        at = now()
        if args.cmd == "bind":
            batch = [bind(state, thread, args.launcher_id)]
        else:
            require(state.get("thread_id"), "Bind the verified Orchestrator thread before any work")
            require(thread == state["thread_id"], "Only the bound Orchestrator thread can update this project")
            if args.cmd == "migrate" and not legacy:
                return state
            for event in batch:
                apply(state, event, at)
                if (event["op"] in ("build", "challenge", "approve")
                        or (event["op"] == "review" and state["phase"] == "awaiting_approval")):
                    verify_file(path.parent.parent, state["build"])
        if state["phase"] in ("awaiting_approval", "approved"):
            check_candidate(state)
        if legacy:
            backup_original(path, raw, state["version"])
            batch.insert(0, dict(op="migrate", schema_version=2))
        wakes.checkpoint(state, at)
        state["version"] += 1
        state["history"].append(dict(at=at.isoformat(), events=batch))
        save(path, state)
        # Confirm the committed snapshot under the writer lock. Do not echo it to the model.
        if json.loads(path.read_bytes()) != state:
            raise ValueError("Could not confirm the saved checkpoint. Inspect show before retrying")
        if state.get("thread_id"):
            render_dashboard(path.parent, state)
        return state
    finally:
        lock.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    refresh = commands.add_parser("refresh", help="Read installed instructions without opening a project")
    refresh.add_argument("--known", dest="known_skill", default="", metavar="REV",
                         help="Return instructions only if the loaded revision changed")
    init = commands.add_parser("init", help="Reserve a new project from the launching thread")
    for arg in ("parent", "name", "baseline"):
        init.add_argument(arg)
    init.add_argument("--launcher-id", help="Original thread when CODEX_THREAD_ID is unavailable")
    show = commands.add_parser("show", help="Read a checkpoint without writing")
    show.add_argument("project")
    detail = show.add_mutually_exclusive_group()
    detail.add_argument("--compact", action="store_true", help="Print just routing, counts and wake status")
    detail.add_argument("--task", help="Inspect one task by ID")
    wake = commands.add_parser("wake", help="Compute the current host action without scheduling or writing")
    wake.add_argument("project")
    wake.add_argument("--leaving", action="store_true", help="Request a heartbeat even for a short ETA")
    for reader in (show, wake):
        reader.add_argument("--known-skill", metavar="REV",
                            help="Include updated instructions if REV differs. Use unknown after context loss.")
    viewer = commands.add_parser("dashboard", help="Refresh the dashboard without changing state")
    viewer.add_argument("project")
    viewer.add_argument("--open", action="store_true", help="Open the view in your browser")
    for name, help_text in (("bind", "Register the new Orchestrator thread once"),
                            ("migrate", "Back up and upgrade a legacy checkpoint"),
                            ("apply", "Read one JSON event or an array from stdin or --file")):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("project")
        command.add_argument("version", type=int)
        command.add_argument("--thread-id", help="Current thread when CODEX_THREAD_ID is unavailable")
        if name == "bind":
            command.add_argument("--launcher-id", help="Verified launcher for older unbound projects")
        if name == "apply":
            command.add_argument("--file", type=Path)
            command.add_argument("--full", action="store_true", help="Return the full show result")
    args = parser.parse_args()
    if args.cmd == "refresh":
        print(json.dumps(skill_status(args.known_skill), separators=(",", ":")))
        return
    if args.cmd == "init":
        state = create(args.name, args.baseline, actor(args.launcher_id))
        folder = Path(args.parent) / args.name
        folder.mkdir()
        path = folder / ".genstack" / "state.json"
        path.parent.mkdir()
        save(path, state)
    else:
        folder = Path(args.project)
        path = folder / ".genstack" / "state.json"
        if args.cmd == "dashboard":
            lock = path.with_suffix(".lock")
            lock.open("x").close()
            try:
                state = load_checkpoint(path.read_bytes())[0]
                require(state.get("thread_id"), "Bind an Orchestrator before starting the dashboard")
                require(render_dashboard(path.parent, state), "Could not refresh the dashboard")
            finally:
                lock.unlink()
            html = (path.parent / "dashboard.html").resolve()
            print(str(html))
            if args.open:
                import webbrowser
                if not webbrowser.open(html.as_uri()):
                    print("No browser available. Open the local path above.", file=sys.stderr)
            return
        if args.cmd in ("show", "wake"):
            state = load_checkpoint(path.read_bytes())[0]
        else:
            state = update(path, args)
    pretty = False
    if args.cmd == "wake":
        result = wakes.instructions(state, now(), args.leaving)
    elif args.cmd == "apply" and not args.full:
        result = receipt(state, changed=True)
    elif args.cmd == "show" and (args.compact or args.task is not None):
        result = receipt(state)
        if args.task is not None:
            require(args.task in state["tasks"], "No such active task")
            result.update(id=args.task, task=state["tasks"][args.task])
    else:
        result = dict(summary(state), project=str(folder.resolve()))
        pretty = True
    # Revision metadata belongs to this readback, never to the project or its history.
    try:
        result.update(skill_status(getattr(args, "known_skill", None)))
    except (OSError, ValueError) as exc:
        # An incomplete installation must not hide the receipt of an already committed write.
        if getattr(args, "known_skill", None) is not None:
            raise
        result["skill_error"] = str(exc)
    print(json.dumps(result, indent=2) if pretty else json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError) as error:
        sys.exit(f"GenStack: {error}")
