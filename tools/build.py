"""Build the paste-in prompt, offline builder, dark diagram and skill license."""
import argparse
import json
from html import escape
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def dashboard_demo():
    """A labeled offline replay, separate from the installed live viewer."""
    from datetime import datetime, timezone
    from runpy import run_path
    import sys

    # Exercise the real ledger and its public projection without writing a checkpoint.
    scripts = ROOT / "genstack/scripts"
    sys.path.insert(0, str(scripts))
    try:
        ledger = run_path(str(scripts / "genstack.py"))
    finally:
        sys.path.pop(0)
    snapshot = run_path(str(scripts / "dashboard.py"))["snapshot"]
    at = datetime(2026, 1, 1, tzinfo=timezone.utc)
    roadmap = "Trim a recording on a waveform, preview the clip and export a WAV."
    state = ledger["create"]("Audio Trimmer", roadmap, "demo-launcher")
    ledger["bind"](state, "demo-orchestrator")
    frames = []

    def event(op, **data):
        ledger["apply"](state, dict(op=op, **data), at)

    def submit(key):
        task = state["tasks"][key]
        event("submit", id=key, by=task["worker"], attempt=task["attempt"], eta_s=90,
              revision=f"{key}-v{task['attempt']}", evidence="Checked with a stereo recording.")

    def review(key, verdict, **options):
        task = state["tasks"][key]
        event("review", id=key, by=task[task["phase"]], attempt=task["attempt"],
              revision=task["revision"], verdict=verdict, evidence="Stereo playback check.",
              eta_s=120, **options)

    def capture():
        state["version"] += 1
        frames.append(snapshot(state))

    event("dashboard", agent="Scout", status="ready")
    event("plan", roadmap=roadmap, goals={"overall": roadmap, "export": "Preserve both channels."},
          acceptance={"overall": dict(method="exercise", reject="Export differs from preview."),
                      "export": "technical"},
          milestones=["Plan", "Import", "Edit", "Export", "Verify", "Approval"])
    event("milestone", step=2)
    rows = [
        ("Waveform editor", "Pulse", "Iris", "xhigh"),
        ("Clip preview", "Echo", "June", "high"),
        ("WAV export", "Atlas", "Kit", "max"),
        ("Keyboard controls", "Nova", "Sage", "high"),
        ("Audio import", "Reed", "Lux", "high"),
        ("Time selection", "Mira", "Fin", "xhigh"),
        ("Edge fades", "Rue", "Jade", "high"),
        ("Undo history", "Vale", "Pip", "high"),
        ("Stereo alignment", "Cleo", "Ash", "xhigh"),
        ("Loop playback", "Lark", "Flint", "high"),
        ("Time ruler", "Wren", "Kai", "high"),
        ("Peak meter", "Sol", "Fern", "high"),
    ]
    for i, (goal, worker, soft, effort) in enumerate(rows, 1):
        event("assign", id=f"T{i}", goal=goal, worker=worker, soft=soft, effort=effort, eta_s=300)
    for key in ("T2", "T3", "T4", "T5", "T6", "T8", "T9", "T11", "T12"):
        submit(key)
    for key in ("T5", "T6", "T11", "T12"):
        review(key, "PASS")
    review("T3", "UNDECIDED", hard="Orbit", hard_effort="xhigh")
    review("T4", "UNDECIDED", hard="Elm")
    review("T4", "UNDECIDED")
    review("T9", "UNDECIDED", hard="Delta", hard_effort="max")
    capture()

    # Follow the waveform pair through escalation, repair and a second review.
    submit("T1")
    review("T2", "PASS")
    capture()

    review("T1", "UNDECIDED", hard="Vega", hard_effort="xhigh")
    submit("T7")
    capture()

    review("T1", "UNDECIDED")
    event("continue", id="T4", attempt=1, reason="Keep arrow keys in the time field.", eta_s=90)
    capture()

    event("continue", id="T1", attempt=1, reason="Keep the playhead aligned during zoom.", eta_s=120)
    review("T9", "UNDECIDED")
    capture()

    submit("T1")
    review("T8", "UNDECIDED", hard="Quill")
    capture()

    review("T1", "PASS")
    review("T3", "PASS")
    capture()

    template = read("genstack/assets/dashboard.html")
    marker = '<script id="demo" type="application/json">null</script>'
    if template.count(marker) != 1:
        raise ValueError("Missing dashboard replay marker")
    payload = json.dumps(frames, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace(marker, marker.replace("null", payload))


def render():
    skill = read("genstack/SKILL.md")
    body = skill.split("---\n", 2)[2]
    prompt, separator, _ = body.partition("\n## Optional host support\n")
    if not separator or not prompt.startswith("\n# GenStack"):
        raise ValueError("Check the skill header and portable section boundary")
    prompt = prompt.strip() + "\n"
    art = read("docs/genstack.svg")
    inverse = re.sub(r"#(?:000|fff)\b", lambda match: "#000" if match[0] == "#fff" else "#fff", art)
    template = read("tools/builder.template.html")
    for marker in ("@@PROMPT@@", "@@DIAGRAM@@"):
        if template.count(marker) != 1:
            raise ValueError("Missing or duplicated template marker " + marker)
    page = template.replace("@@DIAGRAM@@", art.strip())
    page = page.replace("@@PROMPT@@", escape(prompt.strip(), quote=False))
    license_text = read("LICENSE")
    charset = '<meta charset="utf-8">'
    page = page.replace(charset, charset + "\n<!--\n" + license_text + "-->", 1)
    return {
        "examples/dashboard.html": dashboard_demo(),
        "GenStack.md": prompt,
        "GenStack.html": page,
        "docs/genstack-dark.svg": inverse,
        "genstack/LICENSE": license_text,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Report stale files without writing")
    args = parser.parse_args()
    stale = []
    for name, data in render().items():
        path = ROOT / name
        if path.is_file() and read(name) == data:
            continue
        stale.append(name)
        if not args.check:
            path.write_bytes(data.encode("utf-8"))
            print("Built", name)
    if stale and args.check:
        raise SystemExit("Run python tools/build.py to refresh " + ", ".join(stale))
    if not stale:
        print("All generated files are current.")


if __name__ == "__main__":
    main()
