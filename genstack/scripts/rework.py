"""Optional component reuse across scoped GenStack replans and rejections."""
from graphlib import CycleError, TopologicalSorter
from hashlib import sha256
import json


METADATA = ("depends_on", "goal_refs", "inputs", "checks")


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _ids(values):
    return (isinstance(values, list) and all(map(_text, values))
            and len(set(values)) == len(values))


def _metadata(record, goals):
    refs = record.get("goal_refs")
    return (_ids(record.get("depends_on")) and _ids(refs) and any(k != "overall" for k in refs)
            and all(_text(goals.get(key)) for key in ["overall", *refs])
            and _text(record.get("inputs")) and _text(record.get("checks")))


def _criteria(task, goals, rules):
    """Bind the assignment to its exact goals without copying long plan text per task."""
    criteria = [(name, goals[name]) for name in ["overall", *task["goal_refs"]]]
    if rules:
        criteria = [(name, value, rules.get(name)) for name, value in criteria]
    return sha256(json.dumps(criteria, sort_keys=True).encode()).hexdigest()


def _current(task, goals, rules):
    return _metadata(task, goals) and task.get("criteria_sha256") == _criteria(task, goals, rules)


def _revisions(tasks, deps):
    result = {}
    for key in deps:
        prior = tasks.get(key, {})
        if (prior.get("integration") is not False or prior.get("phase") != "passed"
                or not _text(prior.get("revision"))):
            raise ValueError("Dependency needs a passed component revision: " + key)
        result[key] = prior["revision"]
    return result


def _required(scope, old):
    """Resolve original edges after earlier replacements received new task IDs."""
    return [scope["replacements"].get(dep, dep) for dep in scope["dependencies"][old]]


def assign(state, event):
    """Attach dependency evidence to a newly created assignment."""
    key = event["id"]
    task = state["tasks"][key]
    if "replaces" in event or any(k in event for k in METADATA):
        if task["integration"] or not _metadata(event, state["goals"]):
            raise ValueError("Provide component depends_on, subsystem goal_refs, inputs and checks")
        task["dependency_revisions"] = _revisions(state["tasks"], event["depends_on"])
        task.update({k: event[k] for k in METADATA})
        task["criteria_sha256"] = _criteria(task, state["goals"], state.get("acceptance"))
    if "replaces" in event:
        old = event["replaces"]
        scope = state.get("rework", {})
        if (task["integration"] or not _text(old) or old == key
                or old not in scope.get("pending", [])):
            raise ValueError("Only a fresh component can replace a pending task")
        if not set(_required(scope, old)).issubset(task.get("depends_on", [])):
            raise ValueError("Replace dependencies first and include their current IDs in depends_on")
        task["replaces"] = old
        scope["replacements"][old] = key
        scope["pending"].remove(old)


def _passed(task):
    stage = task.get("reviewed_by")
    roles = ["worker", "soft"] + (["hard"] if stage == "hard" else [])
    return (task.get("phase") == "passed" and task.get("verdict") == "PASS"
            and stage in ("soft", "hard") and task.get("integration") is False
            and all(_text(task.get(k)) for k in ["revision", "evidence", "finding", *roles])
            and len({task[k].strip().casefold() for k in roles}) == len(roles))


def _scope(state, changed):
    parts = {k: t for k, t in state["tasks"].items()
             if not t["integration"] and t["phase"] != "retired"}
    previous = state.get("rework", {})
    edges = {k: _required(previous, k) for k in previous.get("pending", [])}
    if not _ids(changed) or not changed or set(changed) - parts.keys() - edges.keys():
        raise ValueError("Name changed component IDs once, including at least one")
    complete = True
    for key, task in parts.items():
        deps = task.get("depends_on")
        if not _ids(deps) or set(deps) - parts.keys():
            complete = False
            deps = []
        edges[key] = deps
        try:
            if (not _current(task, state["goals"], state.get("acceptance"))
                    or task.get("dependency_revisions") != _revisions(parts, deps)
                    or task.get("phase") == "passed" and not _passed(task)):
                complete = False
        except ValueError:
            complete = False
    try:
        order = list(TopologicalSorter(edges).static_order())
    except CycleError:
        # Inconsistent old metadata cannot support reuse or a safe ordering.
        complete = False
        edges = {key: [] for key in edges}
    candidates = {}
    if complete:
        for key in order:
            if (key in parts and key not in changed and _passed(parts[key])
                    and candidates.keys() >= set(edges[key])):
                candidates[key] = parts[key]
    return dict(changed=changed, dependencies=edges, pending=list(edges), replacements={},
                kept=[], candidates=candidates)


def withdraw(state, event):
    """Discard the candidate. Nothing is active again until a new plan is checked."""
    if "changed" in event:
        state["rework"] = _scope(state, event["changed"])
    else:
        state.pop("rework", None)
    state.update(tasks={}, phase="planning")
    for key in ("revision", "checks", "build", "approval", "roadmap", "milestones", "step"):
        state.pop(key, None)


def _proof(record):
    return isinstance(record, dict) and all(_text(record.get(k))
                                            for k in ("revision", "inputs", "checks", "evidence"))


def _matches(task, proof, goals, rules):
    return (_current(task, goals, rules) and _proof(proof)
            and all(task.get(k) == proof[k] for k in ("revision", "inputs", "checks")))


def plan(state, event):
    """Recheck attested results against the actual new goals, in dependency order."""
    scope = state.get("rework")
    if scope is None:
        if "reuse" in event:
            raise ValueError("Reuse requires a scoped replan or rejection")
        return
    reuse = event.get("reuse", {})
    if not isinstance(reuse, dict) or reuse.keys() - scope["dependencies"].keys():
        raise ValueError("Name known component IDs in reuse")
    candidates = scope.pop("candidates")
    if not all(map(_proof, reuse.values())):
        return
    for key in TopologicalSorter(scope["dependencies"]).static_order():
        task = candidates.get(key)
        if (task and key in reuse and _passed(task)
                and _matches(task, reuse[key], event["goals"], state.get("acceptance"))
                and state["tasks"].keys() >= set(task["depends_on"])):
            state["tasks"][key] = dict(task, reuse=reuse[key])
            scope["kept"].append(key)
            scope["pending"].remove(key)


def check(state):
    """Require coverage of every original component at build and handoff."""
    scope = state.get("rework")
    if scope is None:
        return
    kept, replaced = set(scope["kept"]), scope["replacements"]
    if (scope["pending"] or kept & replaced.keys() or kept & set(scope["changed"])
            or kept | replaced.keys() != scope["dependencies"].keys()):
        raise ValueError("Replace all pending components before building")
    tasks = state["tasks"]
    rules = state.get("acceptance")
    for old in scope["dependencies"]:
        task = tasks.get(replaced.get(old, old), {})
        deps = task.get("depends_on", [])
        if (not _passed(task) or not _ids(deps) or not set(_required(scope, old)).issubset(deps)
                or task.get("dependency_revisions", {}) != _revisions(tasks, deps)
                or old in replaced and (task.get("replaces") != old or not _current(task, state["goals"], rules))
                or old in kept and not _matches(task, task.get("reuse"), state["goals"], rules)):
            raise ValueError("Missing or stale rework evidence for " + old)
