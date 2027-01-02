"""Exercise installed skill updates without changing a real skill or project."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from .test_checkpoint import REPORT, SHA, checkpoint
    from .test_ledger import LAUNCHER, ORCHESTRATOR, PLAN, TARGET, assign
else:
    from test_checkpoint import REPORT, SHA, checkpoint
    from test_ledger import LAUNCHER, ORCHESTRATOR, PLAN, TARGET, assign

HERE = Path(__file__).resolve().parent
CORE = ("SKILL.md", "references/codex.md")


def snapshot(folder):
    return {p: (p.stat().st_mtime_ns, p.read_bytes()) for p in folder.rglob("*") if p.is_file()}


class Refresh(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.parent = Path(tmp.name)
        self.skill = shutil.copytree(HERE.parent / "genstack", self.parent / "installed",
                                     ignore=shutil.ignore_patterns("__pycache__"))
        self.project = self.parent / "Report"

    def run_cli(self, *args, actor=None, event=None, fail=False):
        env = dict(os.environ, PYTHONUTF8="1")
        env.pop("CODEX_THREAD_ID", None)
        if actor:
            env["CODEX_THREAD_ID"] = actor
        result = subprocess.run([sys.executable, "-B", str(self.skill / "scripts/genstack.py"),
                                 *map(str, args)], cwd=self.project if self.project.exists() else self.parent,
                                env=env, input=json.dumps(event).encode() if event else b"",
                                capture_output=True, timeout=10)
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_fresh(self, response):
        self.assertRegex(response["skill_revision"], r"^[0-9a-f]{64}$")
        self.assertIs(response["reload"], True)
        self.assertEqual(response["instructions"],
                         {name: (self.skill / name).read_bytes().decode("utf-8") for name in CORE})
        return response["skill_revision"]

    def bind_project(self):
        self.run_cli("init", self.parent, self.project.name, TARGET, actor=LAUNCHER)
        return self.run_cli("bind", self.project, 0, actor=ORCHESTRATOR)

    def test_project_free_refresh_tracks_content_and_ignores_cache(self):
        before = snapshot(self.parent)
        known = self.assert_fresh(self.run_cli("refresh"))
        self.assertEqual(snapshot(self.parent), before)
        cache = self.skill / "scripts/__pycache__"
        cache.mkdir()
        (cache / "genstack.pyc").write_bytes(b"cache")
        (self.skill / "notes.txt").write_bytes(b"unrelated")
        (self.skill / "SKILL.md").touch()
        same = self.run_cli("refresh", "--known", known)
        self.assertIs(same["reload"], False)
        self.assertEqual(same, dict(skill_revision=known, reload=False))
        for name in (*CORE, "references/ledger.md", "scripts/wakes.py"):
            with self.subTest(name=name):
                path = self.skill / name
                path.write_bytes(path.read_bytes() + "\n# Updated café\r\n".encode())
                updated = self.assert_fresh(self.run_cli("refresh", "--known", known))
                self.assertNotEqual(updated, known)
                known = updated

    def test_missing_instructions_never_fall_back_to_project(self):
        for name in CORE:
            with self.subTest(name=name):
                local = self.project / name
                local.parent.mkdir(parents=True, exist_ok=True)
                local.write_bytes(b"local override")
                installed = self.skill / name
                original = installed.read_bytes()
                installed.unlink()
                self.run_cli("refresh", fail=True)
                installed.write_bytes(original)

    def test_reload_preserves_active_assignment_and_scheduled_heartbeat(self):
        self.bind_project()
        working = self.run_cli("apply", self.project, 1, actor=ORCHESTRATOR,
                               event=[PLAN, assign(seconds=900)])
        due = working["next_wake_utc"]
        timer = dict(op="wake", status="scheduled", id="fixture-host", cycle=1,
                     thread_id=ORCHESTRATOR, due_utc=due, scheduled_utc=due)
        receipt = self.run_cli("apply", self.project, 2, actor=ORCHESTRATOR, event=timer)
        known = receipt["skill_revision"]
        before = snapshot(self.project)
        (self.skill / "references/codex.md").write_bytes(b"Updated host instructions")
        shown = self.run_cli("show", self.project, "--known-skill", known)
        wake = self.run_cli("wake", self.project, "--known-skill", known)
        self.assertEqual(self.assert_fresh(shown), self.assert_fresh(wake))
        self.assertNotEqual(shown["skill_revision"], known)
        task = shown["tasks"]["A"]
        self.assertEqual((task["phase"], task["worker"], task["soft"], task["eta"]),
                         ("worker", "A-W", "A-S", due))
        self.assertEqual((wake["action"], wake["id"], wake["due_utc"], wake["scheduled_utc"]),
                         ("scheduled", timer["id"], due, due))
        self.assertEqual(snapshot(self.project), before)

    def test_update_during_pause_keeps_receipts_small_and_project_unchanged(self):
        bound = self.bind_project()
        paused = self.run_cli("apply", self.project, 1, actor=ORCHESTRATOR,
                              event=dict(op="pause", reason="User paused"))
        known = self.run_cli("refresh")["skill_revision"]
        for receipt in (bound, paused):
            self.assertEqual(receipt["skill_revision"], known)
            self.assertNotIn("instructions", receipt)
        saved = json.loads((self.project / ".genstack/state.json").read_bytes())
        self.assertNotIn("skill_revision", saved)
        (self.project / "SKILL.md").write_text("local override", encoding="utf-8")
        (self.skill / "SKILL.md").write_bytes(b"New installed instructions")
        before = snapshot(self.project)
        current = self.assert_fresh(self.run_cli("refresh", "--known", known))
        self.assertNotEqual(current, known)
        reads = (("show", self.project), ("show", self.project, "--compact"), ("wake", self.project))
        for command in reads:
            with self.subTest(command=command):
                plain = self.run_cli(*command)
                self.assertEqual(plain["skill_revision"], current)
                self.assertNotIn("instructions", plain)
                fresh = self.run_cli(*command, "--known-skill", known)
                self.assertEqual(self.assert_fresh(fresh), current)
                self.assertEqual(fresh["version"], paused["version"])
                if command[0] == "wake":
                    self.assertEqual(fresh["action"], "stop")
                else:
                    self.assertEqual(fresh["phase"], "paused")
                same = self.run_cli(*command, "--known-skill", current)
                self.assertIs(same["reload"], False)
                self.assertEqual(same, dict(plain, reload=False))
        self.assertEqual(snapshot(self.project), before)

    def test_legacy_approval_gates_survive_refresh_without_migration(self):
        path = self.project / ".genstack/state.json"
        path.parent.mkdir(parents=True)
        (self.project / "report.txt").write_bytes(REPORT)
        for approved in (False, True):
            with self.subTest(approved=approved):
                state = checkpoint(approved)
                path.write_bytes(json.dumps(state).encode())
                before = snapshot(self.project)
                shown = self.run_cli("show", self.project, "--known-skill", "unknown")
                self.assert_fresh(shown)
                self.assertEqual((shown["phase"], shown["revision"]), (state["phase"], SHA))
                self.assertEqual(shown["approval"], state["approval"])
                wake = self.run_cli("wake", self.project, "--known-skill", "unknown")
                self.assert_fresh(wake)
                self.assertEqual(wake["action"], "stop")
                self.assertEqual(snapshot(self.project), before)


if __name__ == "__main__":
    unittest.main()
