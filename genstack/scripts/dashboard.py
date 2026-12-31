"""Publish a local, read-only view of a GenStack checkpoint."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile


TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "dashboard.html"


def _text(record, key, default=None):
    value = record.get(key)
    return value if isinstance(value, str) else default


def _number(record, key, default):
    value = record.get(key)
    return value if type(value) is int else default


def _task(task_id, task):
    row = dict(id=task_id, goal=_text(task, "goal"), phase=_text(task, "phase"),
               attempt=_number(task, "attempt", 1), worker=_text(task, "worker"),
               soft=_text(task, "soft"), effort=_text(task, "effort", "high"),
               hard_effort=_text(task, "hard_effort", "high"), eta=_text(task, "eta"),
               integration=task.get("integration") is True, verdict=_text(task, "verdict"),
               reviewed_by=_text(task, "reviewed_by"))
    if _text(task, "hard") is not None:
        row["hard"] = task["hard"]
    return row


def snapshot(state):
    """Select public fields explicitly, including inside nested records."""
    dashboard = state.get("dashboard") or {"status": "pending", "effort": "low"}
    updated = next((entry["at"] for entry in reversed(state.get("history", []))
                    if isinstance(entry, dict) and _text(entry, "at")), None)
    return dict(
        name=_text(state, "name"), phase=_text(state, "phase"),
        cycle=_number(state, "cycle", 1), version=_number(state, "version", 0),
        updated=updated, roadmap=_text(state, "roadmap", ""),
        milestones=[m for m in state.get("milestones", []) if isinstance(m, str)],
        step=_number(state, "step", 0), built=bool(state.get("build")),
        dashboard={key: _text(dashboard, key) for key in ("agent", "effort", "status")},
        tasks=[_task(key, task) for key, task in state["tasks"].items()
               if task["phase"] != "retired"],
    )


def _replace(path, content):
    stream = NamedTemporaryFile(dir=path.parent, delete=False)
    temporary = Path(stream.name)
    try:
        with stream:
            stream.write(content)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)

def publish(folder, state):
    """Refresh the standalone viewer and its data without changing the ledger."""
    folder = Path(folder)
    html = folder / "dashboard.html"
    template = TEMPLATE.read_bytes()
    if not html.exists() or html.read_bytes() != template:
        _replace(html, template)
    payload = json.dumps(snapshot(state), ensure_ascii=False, separators=(",", ":"))
    for char in "<>&\u2028\u2029":
        payload = payload.replace(char, f"\\u{ord(char):04x}")
    _replace(folder / "dashboard-data.js", f"window.genstackUpdate({payload});\n".encode("utf-8"))
