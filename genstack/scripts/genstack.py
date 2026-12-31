"""Optional, local GenStack ledger. Python 3.9+, standard library only."""
import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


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


def fresh(state, event, *roles):
    ids = fields(event, *roles)
    for name in ids.values():
        key = name.strip().casefold()
        require(key not in state["used"], "Use a fresh, distinct agent ID for " + name)
        state["used"].append(key)
    return ids


def create(name, baseline):
    require(name == name.strip() and name and not name.endswith(".")
            and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            and not re.fullmatch(r"(?i)(?:con|prn|aux|nul|com\d|lpt\d)(?:\..*)?", name),
            "Give a short, safe project name without a path")
    require(baseline.strip() and baseline.strip() != "[Target Baseline]", "Provide a target")
    return dict(name=name, lead=name + " | Lead Agent", baseline=baseline,
                phase="planning", cycle=1, version=0, tasks={}, decisions=[],
                feedback=[], task_ids=[], used=["lead", (name + " | lead agent").casefold()], history=[])


def apply(state, event, at):
    """Mutate a private working copy. The CLI commits only complete batches."""
    require(isinstance(event, dict), "Each event must be an object")
    op = string(event, "op")
    phase = state["phase"]
    tasks = state["tasks"]
    require(phase != "approved", "This revision is closed")
    if phase == "paused":
        require(op == "resume", "Resume before updating a paused run")
        state["phase"] = state.pop("previous")
        state.pop("blocker")
        return
    if op == "pause":
        state.update(previous=phase, phase="paused", blocker=string(event, "reason"))
        return
    if op == "decision":
        record = fields(event, "question", "choice", "alternatives", "why")
        state["decisions"].append(dict(record, cycle=state["cycle"]))
        return
    if op == "replan" and phase in ("working", "awaiting_approval"):
        state.update(tasks={}, phase="planning", change=string(event, "reason"))
        if phase == "awaiting_approval":
            state["cycle"] += 1
        for key in ("revision", "checks", "build"):
            state.pop(key, None)
        return
    if phase == "awaiting_approval":
        require(op in ("approve", "reject"), "Awaiting explicit user feedback")
        require(string(event, "revision") == state["revision"]
                and type(event.get("cycle")) is int and event["cycle"] == state["cycle"], "Wrong revision or cycle")
        reply = fields(event, "user_ref")
        if op == "approve":
            state.update(phase="approved", approval=reply)
            return
        state["feedback"].append(dict(reply, cycle=state["cycle"],
                                      feedback=event.get("feedback", "")))
        state.update(cycle=state["cycle"] + 1, phase="planning", tasks={})
        for key in ("revision", "checks", "build"):
            state.pop(key)
        return
    if op == "plan":
        require(phase == "planning", "Use replan to reopen an active plan")
        goals = event.get("goals")
        require(isinstance(goals, dict) and "overall" in goals and len(goals) >= 2,
                "Include an overall goal and the subsystem goals")
        for key in goals:
            require(key.strip(), "Provide named goals")
            string(goals, key)
        state.update(phase="working", goals=goals, roadmap=string(event, "roadmap"))
        return
    require(phase == "working", "Record a plan first")
    if op == "build":
        require(string(event, "by") == "lead", "The Lead must assemble and check the build")
        parts = {k: t for k, t in tasks.items() if not t["integration"]}
        require(parts and all(t["phase"] == "passed" for t in parts.values()),
                "All component tasks must pass before assembly")
        state["build"] = fields(event, "revision", "evidence")
        state["tasks"] = parts
        return
    key = string(event, "id")
    if op in ("assign", "integrate"):
        require(key not in state["task_ids"], "Task ID already used")
        require(not any(t["integration"] for t in tasks.values()),
                "Replan before adding work during integration")
        if op == "integrate":
            require("build" in state, "Record a verified Lead build first")
        else:
            require("build" not in state, "Use replan before changing the assembled work")
        tasks[key] = dict(goal=string(event, "goal"), phase="worker",
                          attempt=1, integration=op == "integrate",
                          eta=deadline(event, at), **fresh(state, event, "worker", "soft"))
        state["task_ids"].append(key)
        return
    require(key in tasks, "No such active task")
    task = tasks[key]
    stage = task["phase"]
    require(stage != "passed" and type(event.get("attempt")) is int
            and event["attempt"] == task["attempt"],
            "Passed task or stale attempt")
    if op == "eta":
        require(stage != "lead", "Lead action is due now")
        task["eta"] = deadline(event, at)
        return
    if op in ("replace", "continue"):
        require(op == "replace" or stage == "lead", "Continue only after escalation")
        if op == "replace":
            task.update(fresh(state, event, "worker", "soft"))
        task.update(phase="worker", attempt=task["attempt"] + 1,
                    next_step=string(event, "reason"), eta=deadline(event, at))
        task.pop("hard", None)
        return
    require(stage != "lead", "Lead must choose continue or replace")
    require(string(event, "by") == task[stage], "Wrong agent for this stage")
    if op == "submit":
        require(stage == "worker", "Awaiting a reviewer")
        if task["integration"]:
            require(string(event, "revision") == state["build"]["revision"],
                    "Verify the exact Lead build")
        task.update(phase="soft", eta=deadline(event, at),
                    **fields(event, "revision", "evidence"))
        return
    require(op == "review" and stage in ("soft", "hard"), "Wrong stage or event")
    require(string(event, "revision") == task["revision"], "Review the current revision")
    verdict = string(event, "verdict")
    task["finding"] = string(event, "evidence")
    if verdict == "PASS":
        if task["integration"]:
            checks = event.get("checks")
            require(isinstance(checks, dict) and checks.keys() == state["goals"].keys(),
                    "Include passing evidence for every planned goal")
            for goal in checks:
                string(checks, goal)
            state.update(phase="awaiting_approval", revision=task["revision"], checks=checks)
        task.update(phase="passed", eta=None)
    elif verdict == "FAIL":
        task.update(phase="worker", attempt=task["attempt"] + 1, eta=deadline(event, at))
        task.pop("hard", None)
    elif verdict == "UNDECIDED":
        if stage == "soft":
            task.update(phase="hard", eta=deadline(event, at), **fresh(state, event, "hard"))
        else:
            task.update(phase="lead", eta=None)
    else:
        raise ValueError("Expected PASS, FAIL or UNDECIDED")


def summary(state):
    visible = {k: v for k, v in state.items() if k not in ("used", "task_ids", "history")}
    visible["next_wake_utc"] = None
    if state["phase"] == "working":
        tasks = list(state["tasks"].values())
        due = [t["eta"] for t in tasks if t["eta"]]
        if any(t["phase"] == "lead" for t in tasks):
            visible["next_action"] = "Lead chooses continue or replace now"
        elif not due:
            visible["next_action"] = ("Assign the integration pair" if "build" in state else
                                      "Lead assembles and checks the build" if tasks else
                                      "Assign the first pair")
        else:
            visible["next_wake_utc"] = min(due)
    return visible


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="cmd", required=True)
    init = commands.add_parser("init", help="Create a new project under an existing parent")
    for arg in ("parent", "name", "baseline"):
        init.add_argument(arg)
    commands.add_parser("show").add_argument("project")
    update = commands.add_parser("apply", help="Read one JSON event or an array from stdin or --file")
    update.add_argument("project")
    update.add_argument("version", type=int)
    update.add_argument("--file", type=Path)
    args = parser.parse_args()
    if args.cmd == "init":
        state = create(args.name, args.baseline)
        folder = Path(args.parent) / args.name
        folder.mkdir()
        path = folder / ".genstack" / "state.json"
        path.parent.mkdir()
        save(path, state)
    else:
        folder = Path(args.project)
        path = folder / ".genstack" / "state.json"
        if args.cmd == "show":
            state = json.loads(path.read_text(encoding="utf-8"))
        else:
            raw = args.file.read_bytes() if args.file else sys.stdin.buffer.read()
            batch = json.loads(raw.decode("utf-8-sig"))
            if not isinstance(batch, list):
                batch = [batch]
            require(batch, "Empty batch")
            if len(batch) > 1:
                require(not any(isinstance(e, dict) and e.get("op") in ("approve", "reject")
                                for e in batch), "Record the user reply as a separate event")
            lock = path.with_suffix(".lock")
            lock.open("x").close()
            try:
                state = json.loads(path.read_text(encoding="utf-8"))
                require(state["version"] == args.version, "Stale version. Run show first.")
                at = now()
                for event in batch:
                    apply(state, event, at)
                state["version"] += 1
                state["history"].append(dict(at=at.isoformat(), events=batch))
                save(path, state)
            finally:
                lock.unlink()
    print(json.dumps(dict(summary(state), project=str(folder.resolve())), indent=2))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as error:
        sys.exit(f"GenStack: {error}")
