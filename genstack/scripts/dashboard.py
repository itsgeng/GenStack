"""Publish a local, read-only view of a GenStack checkpoint."""
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "dashboard.html"
WAKE_ACTIONS = ("wait", "arm", "scheduled", "replace", "cancel", "check", "stop")


def _text(record, key, default=None):
    value = record.get(key)
    return value if isinstance(value, str) else default


def _number(record, key, default):
    value = record.get(key)
    return value if type(value) is int else default


def _task(task_id, task, kept):
    row = dict(id=task_id, goal=_text(task, "goal"), phase=_text(task, "phase"),
               attempt=_number(task, "attempt", 1), worker=_text(task, "worker"),
               soft=_text(task, "soft"), effort=_text(task, "effort", "high"),
               hard_effort=_text(task, "hard_effort", "high"), eta=_text(task, "eta"),
               integration=task.get("integration") is True, verdict=_text(task, "verdict"),
               reviewed_by=_text(task, "reviewed_by"))
    if _text(task, "hard") is not None:
        row["hard"] = task["hard"]
    first = task.get("first_review")
    if row["integration"] and isinstance(first, dict) and first.get("stage") in ("soft", "hard"):
        row["provisional"] = first["stage"]
        if first["stage"] == "hard" and _text(first, "by"):
            row["provisional_hard"] = first["by"]
            effort = first.get("effort")
            row["provisional_effort"] = effort if effort in ("high", "xhigh", "max") else "high"
    action = task.get("retry_action")
    if row["phase"] == "lead" and (action in ("replace", "replan") or
                                    "provisional" in row and action in ("challenge", "rebuild")):
        row["retry_action"] = action
    if row["phase"] == "passed" and task_id in kept:
        row["reused"] = True
    return row


def _utc(record, key):
    value = _text(record, key, "")
    if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
                    r"(?:\.[0-9]+)?(?:Z|\+00:00)", value):
        return value


def snapshot(state, *, wake=None):
    """Select public fields explicitly, including inside nested records."""
    dashboard = state.get("dashboard") or {"status": "pending", "effort": "low"}
    updated = next((entry["at"] for entry in reversed(state.get("history", []))
                    if isinstance(entry, dict) and _text(entry, "at")), None)
    kept = {key for key in (state.get("rework") or {}).get("kept", []) if isinstance(key, str)}
    view = dict(
        name=_text(state, "name"), phase=_text(state, "phase"),
        cycle=_number(state, "cycle", 1), version=_number(state, "version", 0),
        updated=updated, roadmap=_text(state, "roadmap", ""),
        milestones=[m for m in state.get("milestones", []) if isinstance(m, str)],
        step=_number(state, "step", 0), built=bool(state.get("build")),
        dashboard={key: _text(dashboard, key) for key in ("agent", "effort", "status")},
        tasks=[_task(key, task, kept) for key, task in state["tasks"].items()
               if task["phase"] != "retired"],
    )
    if isinstance(wake, dict) and wake.get("action") in WAKE_ACTIONS:
        view["wake"] = dict(action=wake["action"], due_utc=_utc(wake, "due_utc"))
        if "scheduled_utc" in wake:
            view["wake"]["scheduled_utc"] = _utc(wake, "scheduled_utc")
    return view


def _replace(path, content):
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def publish(folder, state, *, wake=None):
    """Refresh the standalone viewer and its data without changing the ledger."""
    folder = Path(folder)
    html = folder / "dashboard.html"
    template = TEMPLATE.read_bytes()
    if not html.exists() or html.read_bytes() != template:
        _replace(html, template)
    payload = json.dumps(snapshot(state, wake=wake), ensure_ascii=False, separators=(",", ":"))
    for char in "<>&\u2028\u2029":
        payload = payload.replace(char, f"\\u{ord(char):04x}")
    _replace(folder / "dashboard-data.js", f"window.genstackUpdate({payload});\n".encode("utf-8"))
