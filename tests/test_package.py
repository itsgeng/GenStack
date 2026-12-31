"""Check the artifacts people download using only the Python standard library."""
from html.parser import HTMLParser
import json
import os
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

    def test_live_dashboard_in_workflow_diagrams(self):
        for name in ("workflow.svg", "genstack.svg", "genstack-dark.svg"):
            diagram = ET.parse(ROOT / "docs" / name)
            labels = {t.text for t in diagram.findall(".//{*}text")}
            self.assertTrue({"Live dashboard", "Light agent"} <= labels, name)
        mermaid = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
        self.assertIn('L -.-> M["Live dashboard<br/>Light agent"]', mermaid)

    def test_readme_swarm_has_its_own_row_and_three_review_pairs(self):
        self.assertIn('src="docs/workflow.svg"', (ROOT / "README.md").read_text(encoding="utf-8"))
        diagram = ET.parse(ROOT / "docs/workflow.svg").getroot()
        self.assertTrue(diagram.find("{*}desc").text)
        self.assertFalse(list(diagram.iter("{http://www.w3.org/2000/svg}script")))
        labels = {t.text: (int(t.get("x")), int(t.get("y"))) for t in diagram.findall(".//{*}text")}
        mermaid = (ROOT / "docs/workflow.md").read_text(encoding="utf-8")
        self.assertIn('swarm["Agent swarm"]', mermaid)
        for i, effort in enumerate(("High", "Extra High", "Max"), 1):
            worker, soft = f"Worker {i} · {effort}", f"Soft audit {i} · Light"
            self.assertIn(f'swarm --> W{i}["{worker}"]', mermaid)
            self.assertIn(f'W{i} --> S{i}["{soft}"]', mermaid)
            self.assertEqual(labels[worker][0], labels[soft][0])
            self.assertGreaterEqual(labels[worker][1] - labels["Agent swarm"][1], 40)
            self.assertGreaterEqual(labels[soft][1] - labels[worker][1], 40)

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
            result = subprocess.check_output(
                [sys.executable, "-B", str(ROOT / "examples/replay.py")], cwd=work, timeout=20,
                env=dict(os.environ, CODEX_THREAD_ID="caller", TMPDIR=work, TEMP=work, TMP=work))
            state = json.loads(result)
            self.assertEqual((state["launcher_id"], state["thread_id"]), ("demo-launcher", "demo-lead"))
            self.assertEqual((state["version"], state["revision"]), (2, "csv-v1"))
            self.assertEqual(state["phase"], "awaiting_approval")
            self.assertEqual(state["build"]["revision"], state["revision"])
            self.assertIsNone(state["next_wake_utc"])
            self.assertTrue(state["decisions"])
            self.assertFalse(Path(state["project"]).exists())
            self.assertEqual(list(Path(work).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
