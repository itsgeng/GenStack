"""Black-box compatibility checks for synthetic SHA-256 checkpoints."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

HERE = Path(__file__).resolve().parent
CLI = Path(os.environ.get("GENSTACK_SCRIPT", HERE.parent / "genstack/scripts/genstack.py")).resolve()
REPORT = b"sample report"
SHA = hashlib.sha256(REPORT).hexdigest()
THREAD = "fixture-thread"
REPLY = dict(op="approve", cycle=2, revision=SHA, user_ref="fixture-reply")


def checkpoint(approved=False):
    approval = dict(status="pending", sha256=SHA, thread=THREAD)
    if approved:
        approval.update(status="approved", at="2025-01-02T00:00:00Z", message="Looks good")
    goals = dict(overall="Generate a report", layout="Keep the heading")
    tasks = {
        "page": dict(goal=goals["layout"], integration=False, phase="pass", attempt=1,
                     worker="writer", soft="editor", eta=None, evidence=["PASS heading"]),
        "verify": dict(goal=goals["overall"], integration=True, phase="pass", attempt=1,
                       worker="tester", soft="reviewer", eta=None,
                       evidence=["Independent worker PASS " + SHA, "Soft PASS heading reviewed"]),
    }
    return dict(name="Report", lead="Report | Lead Agent", baseline=goals["overall"],
                phase="approved" if approved else "awaiting_approval", cycle=2, version=7,
                goals=goals, roadmap="Write and verify", tasks=tasks, task_ids=list(tasks),
                used=["lead", "report | lead agent", "writer", "editor", "tester", "reviewer"],
                leadThread=THREAD, approval=approval,
                build=dict(file="report.txt", sha256=SHA, lead="PASS smoke test",
                           evidence=["Generated one page"], independent="PASS report opens",
                           soft="PASS heading present"),
                decisions=[dict(cycle=1, question="Format?", choice="Text",
                                alternatives="HTML", why="Readable offline")],
                feedback=[dict(cycle=1, user_ref="prior", feedback="Add heading")],
                history=[dict(at="2025-01-01T00:00:00Z", events=[dict(op="build", sha256=SHA)])])


class Checkpoint(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(tmp.cleanup)
        self.project = Path(tmp.name) / "Report"
        self.file = self.project / ".genstack/state.json"
        self.backup = self.file.with_name("state.v7.bak")
        self.file.parent.mkdir(parents=True)
        (self.project / "report.txt").write_bytes(REPORT)
        self.original = checkpoint()
        self.write(self.original)

    def write(self, state):
        self.file.write_bytes(json.dumps(state).encode())

    def run_cli(self, command, *args, event=None, thread=THREAD, fail=False):
        if command == "apply":
            args = (*args, "--full")
        before = self.file.read_bytes()
        result = subprocess.run([sys.executable, "-B", str(CLI), command, str(self.project),
                                 *map(str, args)], cwd=self.project.parent, timeout=10,
                                env=dict(os.environ, CODEX_THREAD_ID=thread, PYTHONUTF8="1"),
                                input=json.dumps(event).encode() if event else b"", capture_output=True)
        if fail or command == "show":
            self.assertEqual(self.file.read_bytes(), before)
        if fail:
            self.assertNotEqual(result.returncode, 0, (command, args, event))
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def assert_candidate(self, state):
        self.assertEqual((state["revision"], state["build"]["revision"]), (SHA, SHA))
        self.assertEqual(state["thread_id"], THREAD)
        self.assertEqual(state["lead"], self.original["lead"])
        self.assertEqual(state["checks"].keys(), self.original["goals"].keys())
        self.assertTrue(all(check.strip() for check in state["checks"].values()))

    def test_show_is_read_only_and_migration_backs_up_original(self):
        before = self.file.read_bytes()
        shown = self.run_cli("show")
        self.assert_candidate(shown)
        self.assertEqual((shown["version"], shown["phase"]), (7, "awaiting_approval"))
        self.assertNotIn("user_ref", shown["approval"])
        self.run_cli("migrate", 6, fail=True)
        self.run_cli("migrate", 7, thread="other", fail=True)
        self.assertEqual(list(self.file.parent.iterdir()), [self.file])
        migrated = self.run_cli("migrate", 7)
        self.assertEqual(self.backup.read_bytes(), before)
        self.assertEqual(migrated["version"], 8)
        self.assertEqual(migrated, self.run_cli("show"))
        saved = json.loads(self.file.read_bytes())
        self.assert_candidate(saved)
        self.assertEqual(saved["history"][:1], self.original["history"])
        self.assertEqual(self.run_cli("apply", 8, event=REPLY)["phase"], "approved")
        self.assertEqual(self.backup.read_bytes(), before)

    def test_recheck_receipts_after_migration(self):
        self.run_cli("migrate", 7)
        original = self.file.read_bytes()
        for field, value in (("build", {"soft": "FAIL"}), ("approval", {"status": "approved"}),
                             ("approval", {"cycle": 1}), ("build", {"sha256": "0" * 64})):
            state = json.loads(original)
            state[field].update(value)
            self.write(state)
            self.run_cli("apply", 8, event=REPLY, fail=True)

    def test_direct_approval_requires_an_exact_separate_reply(self):
        self.run_cli("apply", 6, event=REPLY, fail=True)
        self.run_cli("apply", 7, event=REPLY, thread="other", fail=True)
        for event in (dict(REPLY, cycle=1), dict(REPLY, revision="0" * 64),
                      dict(REPLY, user_ref=" "), [REPLY, REPLY]):
            self.run_cli("apply", 7, event=event, fail=True)
        state = self.run_cli("apply", 7, event=REPLY)
        self.assert_candidate(state)
        self.assertEqual((state["phase"], state["version"]), ("approved", 8))
        self.assertEqual(state["approval"]["user_ref"], REPLY["user_ref"])
        self.assertEqual(state, self.run_cli("show"))

    def test_changed_file_blocks_approval_but_allows_rejection(self):
        (self.project / "report.txt").write_bytes(b"edited report")
        self.run_cli("apply", 7, event=REPLY, fail=True)
        event = dict(REPLY, op="reject", feedback="Rebuild the original report")
        state = self.run_cli("apply", 7, event=event)
        self.assertEqual((state["phase"], state["cycle"]), ("planning", 3))

    def test_direct_rejection_preserves_records_and_retires_candidate(self):
        event = dict(REPLY, op="reject", feedback="Use a shorter heading")
        before = self.file.read_bytes()
        state = self.run_cli("apply", 7, event=event)
        self.assertEqual(self.backup.read_bytes(), before)
        self.assertEqual((state["phase"], state["cycle"], state["version"]), ("planning", 3, 8))
        self.assertFalse(state["tasks"])
        for key in ("revision", "checks", "build", "approval"):
            self.assertNotIn(key, state)
        for key in ("baseline", "decisions"):
            self.assertEqual(state[key], self.original[key])
        self.assertEqual(state["feedback"][:-1], self.original["feedback"])
        self.assertEqual(state["feedback"][-1]["feedback"], event["feedback"])
        self.assertEqual(json.loads(self.file.read_bytes())["history"][:1], self.original["history"])
        self.assertEqual(state, self.run_cli("show"))
        self.run_cli("apply", 8, event=REPLY, fail=True)

    def test_existing_approval_stays_closed(self):
        approved = checkpoint(approved=True)
        self.write(approved)
        state = self.run_cli("show")
        self.assert_candidate(state)
        self.assertEqual(state["phase"], "approved")
        self.assertEqual(state["approval"], approved["approval"])
        for op in ("approve", "reject"):
            self.run_cli("apply", 7, event=dict(REPLY, op=op), fail=True)
        self.assertEqual(self.run_cli("migrate", 7)["approval"], approved["approval"])

    def test_older_approval_preserves_preexisting_orchestrator_named_reviewer(self):
        approved = checkpoint(approved=True)
        approved["tasks"]["verify"]["soft"] = "Orchestrator"
        approved["used"].append("orchestrator")
        self.write(approved)
        before = self.file.read_bytes()
        shown = self.run_cli("show")
        self.assertEqual(shown["tasks"]["verify"]["soft"], "Orchestrator")
        self.assertEqual(shown["approval"], approved["approval"])
        self.assertEqual(self.file.read_bytes(), before)
        self.run_cli("apply", 7, event=REPLY, fail=True)

    def test_approved_state_requires_an_actual_reply(self):
        state = checkpoint(approved=True)
        del state["approval"]["message"]
        self.write(state)
        self.run_cli("show", fail=True)
        self.run_cli("migrate", 7, fail=True)

    def test_legacy_review_requires_independent_roles(self):
        for role, actor in (("worker", THREAD), ("soft", THREAD.upper()),
                            ("hard", "tester"), ("worker", "lead"),
                            ("soft", "Report | Lead Agent"), ("soft", "launcher")):
            with self.subTest(role=role, actor=actor):
                state = checkpoint()
                state["launcher_id"] = "launcher"
                state["tasks"]["verify"][role] = actor
                self.write(state)
                self.run_cli("migrate", 7, fail=True)
                self.run_cli("apply", 7, event=REPLY, fail=True)
                self.assertFalse(self.backup.exists())

    def test_legacy_components_need_passing_evidence(self):
        for evidence in (None, [], ["FAIL heading"]):
            with self.subTest(evidence=evidence):
                state = checkpoint()
                page = state["tasks"]["page"]
                if evidence is None:
                    del page["evidence"]
                else:
                    page["evidence"] = evidence
                self.write(state)
                self.run_cli("migrate", 7, fail=True)
                self.run_cli("apply", 7, event=REPLY, fail=True)
                self.assertFalse(self.backup.exists())

    def test_conflicts_and_incomplete_receipts_cannot_be_signed(self):
        for field, value in (("approval.sha256", "0" * 64), ("approval.thread", "other"),
                             ("approval.status", "approved"), ("build.revision", "older"),
                             ("build.evidence", []), ("build.independent", "FAIL"),
                             ("build.soft", ""), ("tasks.verify.phase", "worker"),
                             ("tasks.verify.evidence", []),
                             ("tasks.verify.evidence", ["Soft PASS " + SHA, "Soft PASS reviewed"]),
                             ("tasks.verify.evidence", ["Independent worker PASS " + SHA,
                                                        "Independent worker PASS reviewed"]),
                             ("tasks.verify.evidence", ["PASS " + "0" * 64, "PASS review"])):
            with self.subTest(field=field, value=value):
                state = checkpoint()
                keys = field.split(".")
                target = state
                for key in keys[:-1]:
                    target = target[key]
                target[keys[-1]] = value
                self.write(state)
                self.run_cli("apply", 7, event=REPLY, fail=True)
                self.run_cli("migrate", 7, fail=True)
                self.assertEqual(list(self.file.parent.iterdir()), [self.file])


if __name__ == "__main__":
    unittest.main()
