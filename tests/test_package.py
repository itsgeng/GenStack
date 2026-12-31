"""Check the artifacts people download using only the Python standard library."""
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


class Builder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.records = []
        self.prompt = []
        self.inside_prompt = False

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag == "textarea" and attributes.get("id") == "instructions":
            self.inside_prompt = True
        for name in ("src", "href", "action"):
            if name in attributes and not attributes[name].startswith("#"):
                self.records.append(attributes[name])

    def handle_endtag(self, tag):
        if tag == "textarea":
            self.inside_prompt = False

    def handle_data(self, data):
        if self.inside_prompt:
            self.prompt.append(data)


class Package(unittest.TestCase):
    def test_offline_prompt(self):
        page = (ROOT / "GenStack.html").read_bytes()
        self.assertIn(b'<meta charset="utf-8">', page[:1024])
        builder = Builder()
        builder.feed(page.decode("utf-8"))
        self.assertEqual(builder.records, [])
        self.assertEqual("".join(builder.prompt).strip(),
                         (ROOT / "GenStack.md").read_text(encoding="utf-8").strip())

    def test_workflow_assets(self):
        for name in ("genstack.svg", "genstack-dark.svg"):
            diagram = ET.parse(ROOT / "docs" / name).getroot()
            _, _, width, height = diagram.get("viewBox").split()
            self.assertEqual(width, height)
            self.assertTrue(diagram.find("{*}desc").text)
            self.assertEqual(list(diagram.iter("{http://www.w3.org/2000/svg}script")), [])

    def test_relative_paths(self):
        for doc in ROOT.rglob("*.md"):
            text = doc.read_text(encoding="utf-8")
            for link in re.findall(r'\]\(([^)]+)\)|(?:srcset|src)="([^"]+)"', text):
                target = (link[0] or link[1]).split("#")[0]
                if target and not target.startswith(("https://", "http://")):
                    path = (doc.parent / target).resolve()
                    self.assertTrue(path.is_relative_to(ROOT) and path.exists(), (doc, target))

    def test_example_stops_for_approval(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as work:
            command = [sys.executable, "-B", str(ROOT / "genstack/scripts/genstack.py")]
            subprocess.run(command + ["init", work, "CsvDemo", "Test CSV filtering"],
                           check=True, stdout=subprocess.PIPE)
            result = subprocess.check_output(command + ["apply", str(Path(work) / "CsvDemo"),
                                                        "0", "--file", str(ROOT / "examples/events.json")])
            state = json.loads(result)
            self.assertEqual(state["phase"], "awaiting_approval")
            self.assertEqual(state["build"]["revision"], state["revision"])
            self.assertIsNone(state["next_wake_utc"])
            self.assertTrue(state["decisions"])


if __name__ == "__main__":
    unittest.main()
