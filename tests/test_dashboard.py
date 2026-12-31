"""Synthetic dashboard fixtures, independent of the installed viewer."""
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "genstack/scripts/dashboard.py"
SPEC = importlib.util.spec_from_file_location("dashboard", SCRIPT)
dashboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(dashboard)


def fixture():
    task = dict(goal="  Music 🎵 " * 50, phase="hard", attempt=2, worker="worker α",
                soft="reviewer β", hard="reviewer γ", eta="2026-01-01T01:00:00Z",
                integration=True, verdict="UNDECIDED", evidence=["private"], finding="private")
    return dict(name="Demo Ω", phase="working", cycle=1, version=4,
                dashboard=dict(agent="viewer", effort="low", status="ready", notes="private"),
                history=[dict(at="2025-01-01T00:00:00Z"), dict(at="2026-01-01T00:00:00Z",
                                                               events=["private"])],
                thread_id="private", baseline="private", feedback=["private"],
                approval=dict(message="private"), decisions=["private"],
                tasks={"demo": task, "private": dict(phase="retired")})


class DashboardTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.folder = root / ".genstack"
        self.folder.mkdir()
        self.template = root / "dashboard.html"
        self.template.write_bytes(b"fixture")
        template_patch = patch.object(dashboard, "TEMPLATE", self.template)
        template_patch.start()
        self.addCleanup(template_patch.stop)
        self.html = self.folder / "dashboard.html"
        self.data = self.folder / "dashboard-data.js"
        self.state = fixture()

    def read_data(self):
        script = self.data.read_text(encoding="utf-8").strip()
        self.assertTrue(script.startswith("window.genstackUpdate(") and script.endswith(");"))
        return json.loads(script[len("window.genstackUpdate("):-2])

    def test_projection(self):
        original = copy.deepcopy(self.state)
        view = dashboard.snapshot(self.state)
        self.assertEqual(self.state, original)
        self.assertEqual(view, dict(
            name="Demo Ω", phase="working", cycle=1, version=4, updated="2026-01-01T00:00:00Z",
            dashboard=dict(agent="viewer", effort="low", status="ready"),
            roadmap="", milestones=[], step=0, built=False,
            tasks=[dict(id="demo", goal="  Music 🎵 " * 50, phase="hard", attempt=2,
                        worker="worker α", soft="reviewer β", hard="reviewer γ", effort="high",
                        hard_effort="high", eta="2026-01-01T01:00:00Z", integration=True,
                        verdict="UNDECIDED", reviewed_by=None)]))
        task = self.state["tasks"]["demo"]
        del task["hard"]
        task.update(phase="worker", effort="low", hard_effort="medium", verdict=None)
        self.state.update(history=[], roadmap="Plan", milestones=["One", "Two"], step=1)
        view = dashboard.snapshot(self.state)
        self.assertIsNone(view["updated"])
        self.assertEqual((view["roadmap"], view["milestones"], view["step"]), ("Plan", ["One", "Two"], 1))
        row = view["tasks"][0]
        self.assertNotIn("hard", row)
        self.assertIsNone(row["verdict"])
        self.assertEqual((row["effort"], row["hard_effort"]), ("low", "medium"))

    def test_safe_script(self):
        self.state.update(roadmap='</script><script>alert("hi")</script>&\u2028\u2029\n\\')
        self.state["milestones"] = ["First", {"notes": "private"}]
        self.state["tasks"]["demo"]["verdict"] = {"notes": "private"}
        dashboard.publish(self.folder, self.state)
        script = self.data.read_text(encoding="utf-8")
        for token in ("<", ">", "&", "\u2028", "\u2029", "private"):
            self.assertNotIn(token, script)
        self.assertIn("🎵", script)
        self.assertEqual(self.read_data()["roadmap"], self.state["roadmap"])

    def test_wake_projection_uses_only_public_plan_fields(self):
        self.state["heartbeat"] = {"id": "private", "scheduled_utc": "private"}
        public = dict(action="scheduled", due_utc="2026-01-01T01:00:00+00:00",
                      scheduled_utc="2026-01-01T00:59:48Z")
        plan = dict(public, id="private", thread_id="private", prompt="private",
                    reason="private", timeout_ms=91000, evidence=["private"])
        dashboard.publish(self.folder, self.state, wake=plan)
        self.assertEqual(self.read_data()["wake"], public)
        self.assertNotIn("private", self.data.read_text(encoding="utf-8"))
        self.assertNotIn("wake", dashboard.snapshot(self.state))
        for action in ("wait", "arm", "replace", "cancel", "check", "stop"):
            wake = dict(action=action, due_utc=None)
            self.assertEqual(dashboard.snapshot(self.state, wake=wake)["wake"], wake)
        plan.update(due_utc="private", scheduled_utc={"id": "private"})
        self.assertEqual(dashboard.snapshot(self.state, wake=plan)["wake"],
                         dict(action="scheduled", due_utc=None, scheduled_utc=None))
        plan["action"] = "private"
        self.assertNotIn("wake", dashboard.snapshot(self.state, wake=plan))

    def test_retry_and_reuse_are_scoped_to_current_task_phase(self):
        task = self.state["tasks"]["demo"]
        task.update(phase="lead", retry_action="replace", retry_reason="private",
                    retry=dict(failed=["private"]), next_step="private")
        self.state["tasks"].update(
            second=dict(task, retry_action="replan"),
            other=dict(task, retry_action="private"),
            kept=dict(task, phase="passed", reuse={"evidence": "private"}),
            fresh=dict(task, phase="passed"))
        self.state["rework"] = dict(kept=["kept", "demo", "private"], candidates={"private": task})
        dashboard.publish(self.folder, self.state)
        view = self.read_data()
        self.assertNotIn("private", json.dumps(view))
        self.assertNotIn("rework", view)
        self.assertEqual({t["id"]: t["retry_action"] for t in view["tasks"] if "retry_action" in t},
                         {"demo": "replace", "second": "replan"})
        self.assertEqual([t["id"] for t in view["tasks"] if t.get("reused")], ["kept"])

    def test_final_review_exposes_roles_without_review_evidence(self):
        task = self.state["tasks"]["demo"]
        first = dict(stage="soft", by=task["soft"], effort="low", checks={"case": "private"},
                     evidence="private", revision="private")
        del task["hard"]
        task.update(first_review=first, phase="lead", retry_action="challenge", verdict="PASS",
                    observations={"case": "private"}, final_checks={"case": "private"})
        self.state["tasks"].update(
            active=dict(task, phase="hard", hard="Fresh reviewer", hard_effort="max",
                        first_review=dict(first, stage="hard", by="Prior auditor", effort="xhigh")),
            failed=dict(task, hard="Other reviewer", verdict="FAIL", retry_action="rebuild"),
            legacy=dict(task, first_review=None),
            component=dict(task, integration=False))
        dashboard.publish(self.folder, self.state)
        view = self.read_data()
        for token in ("private", "first_review", "checks", "observations"):
            self.assertNotIn(token, json.dumps(view))
        rows = {row["id"]: row for row in view["tasks"]}
        self.assertEqual(rows["demo"]["provisional"], "soft")
        self.assertNotIn("hard", rows["demo"])
        active = rows["active"]
        self.assertEqual((active["provisional"], active["provisional_hard"], active["provisional_effort"]),
                         ("hard", "Prior auditor", "xhigh"))
        self.assertEqual((active["hard"], active["hard_effort"]), ("Fresh reviewer", "max"))
        self.assertEqual({k: t["retry_action"] for k, t in rows.items() if "retry_action" in t},
                         {"demo": "challenge", "failed": "rebuild"})
        for key in ("legacy", "component"):
            self.assertNotIn("provisional", rows[key])

    def test_refresh(self):
        ledger = self.folder / "state.json"
        ledger.write_bytes(b"private")
        dashboard.publish(self.folder, self.state)
        self.assertEqual(self.html.read_bytes(), b"fixture")
        self.state.update(tasks={}, version=5)
        with patch.object(dashboard, "_replace", wraps=dashboard._replace) as replace:
            dashboard.publish(self.folder, self.state)
            self.assertEqual([call.args[0] for call in replace.call_args_list], [self.data])
        self.assertEqual(self.read_data(), dashboard.snapshot(self.state))
        self.template.write_bytes(b"updated")
        dashboard.publish(self.folder, self.state)
        self.assertEqual(self.html.read_bytes(), b"updated")
        self.assertEqual(ledger.read_bytes(), b"private")

    def test_failed_replace_keeps_previous_data(self):
        dashboard.publish(self.folder, self.state)
        previous = self.data.read_bytes()
        self.state["version"] += 1
        with patch.object(Path, "replace", side_effect=OSError), self.assertRaises(OSError):
            dashboard.publish(self.folder, self.state)
        self.assertEqual(self.data.read_bytes(), previous)
        self.assertEqual(set(self.folder.iterdir()), {self.html, self.data})

    def test_many_tasks(self):
        task = self.state["tasks"]["demo"]
        self.state["tasks"] = {str(i): dict(task, worker=f"worker {i}") for i in range(1000)}
        dashboard.publish(self.folder, self.state)
        self.assertEqual([t["id"] for t in self.read_data()["tasks"]], list(self.state["tasks"]))


if __name__ == "__main__":
    unittest.main()
