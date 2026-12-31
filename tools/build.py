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
    rows = [
        ("Waveform editor", "Pulse", "Iris", "xhigh"),
        ("Clip preview", "Echo", "June", "high"),
        ("WAV export", "Atlas", "Kit", "max"),
        ("Keyboard controls", "Nova", "Sage", "high"),
        ("Audio import", "Reed", "Lux", "high"),
        ("Time selection", "Mira", "Fin", "xhigh"),
    ]
    frames = []
    for version, stages in enumerate([
        ("worker", "soft", "hard", "worker"),
        ("soft", "soft", "hard", "worker"),
        ("soft", "passed", "hard", "soft"),
        ("passed", "passed", "passed", "passed"),
    ], 1):
        tasks = []
        for i, ((goal, worker, soft, effort), phase) in enumerate(zip(rows, stages + ("passed", "passed")), 1):
            task = dict(id=f"T{i}", goal=goal, worker=worker, soft=soft, effort=effort,
                        attempt=1, phase=phase, integration=False, eta=None, verdict=None)
            if i == 3:
                task.update(hard="Orbit", hard_effort="xhigh", verdict="UNDECIDED", reviewed_by="soft")
            if phase == "passed":
                task.update(verdict="PASS", reviewed_by="hard" if i == 3 else "soft")
            tasks.append(task)
        frames.append(dict(name="Audio Trimmer", version=version, cycle=1, phase="working",
                           roadmap="Trim a recording on a waveform, preview the clip and export a WAV.",
                           milestones=[], step=0, tasks=tasks,
                           dashboard=dict(agent="Scout", effort="low", status="ready")))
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
