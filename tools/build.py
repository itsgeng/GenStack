"""Build the paste-in prompt, offline builder, dark diagram and skill license."""
import argparse
from html import escape
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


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
