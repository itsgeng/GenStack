"""Black-box ledger tests with disposable fixtures and synthetic sign-off.

Run with Python 3.9+ from a writable checkout. GENSTACK_SCRIPT can point to
an alternate ledger script. No live agents or external services are used.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TEST_DIR = Path(__file__).resolve().parent
DEFAULT_SCRIPT = TEST_DIR.parent / "genstack" / "scripts" / "genstack.py"
CLI = Path(os.environ.get("GENSTACK_SCRIPT", DEFAULT_SCRIPT)).resolve()
TARGET = "Render a local cue list.\nKeep all case and punctuation."
PLAN = dict(op="plan", roadmap="parse, render, integrate",
            goals={"overall": "consistent cue list", "parser": "preserve spelling"})
DECISION = dict(op="decision", question="How to display labels?", choice="Raw labels",
                alternatives="Quoted labels make whitespace explicit", why="Keep labels readable")
CHECKS = {"overall": "local playback fixture ok", "parser": "preserved 12/12 labels"}


def assign(task="A", seconds=90, integrate=False):
    return dict(op="integrate" if integrate else "assign", id=task, goal="exercise " + task,
                worker=task + "-W", soft=task + "-S", eta_s=seconds)


def submit(task="A", attempt=1, version="v1", **changes):
    return dict(dict(op="submit", id=task, by=task + "-W", attempt=attempt, revision=version,
                     evidence="fixture run", eta_s=15), **changes)


def review(task="A", attempt=1, version="v1", verdict="PASS", **changes):
    return dict(dict(op="review", id=task, by=task + "-S", attempt=attempt,
                     revision=version, verdict=verdict, evidence="review fixture"), **changes)


def build(version="v1", **changes):
    return dict(dict(op="build", by="lead", revision=version,
                     evidence="Lead assembled the parts and ran a smoke test"), **changes)


def sign(op="approve", cycle=1, version="v1", **changes):
    return dict(dict(op=op, cycle=cycle, revision=version, user_ref="synthetic-response"), **changes)


def successful_cycle(prefix="", version="v1"):
    task, verify = prefix + "A", prefix + "I"
    return [PLAN, assign(task), submit(task, version=version), review(task, version=version),
            build(version), assign(verify, integrate=True), submit(verify, version=version),
            review(verify, version=version, checks=CHECKS)]


class Ledger(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="genstack-test-", dir=str(TEST_DIR))
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name)
        self.project = self.parent / "Cue List"
        self.file = self.project / ".genstack" / "state.json"
        self.state = self.run_cli("init", self.parent, self.project.name, TARGET)

    def run_cli(self, *args, raw=None, fail=False):
        result = subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)],
                                cwd=self.parent, input=raw, capture_output=True, timeout=10,
                                env=dict(os.environ, TMP=str(self.parent), TEMP=str(self.parent),
                                         PYTHONUTF8="1"))
        if fail:
            self.assertNotEqual(result.returncode, 0, f"Accepted {args} {raw!r}")
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, f"{args}: {result.stderr!r}")
        return json.loads(result.stdout)

    def change(self, *events, fail=False, version=None, use_file=False):
        if version is None:
            version = self.state["version"]
        raw = json.dumps(events[0] if len(events) == 1 else events).encode()
        args = ["apply", self.project, version]
        if use_file:
            path = self.parent / "batch.json"
            path.write_bytes(b"\xef\xbb\xbf" + raw)
            args.extend(["--file", path])
            raw = None
        previous = self.file.read_bytes()
        state = self.run_cli(*args, raw=raw, fail=fail)
        if fail:
            self.assertEqual(self.file.read_bytes(), previous)
        else:
            self.assertEqual(state["version"], version + 1)
            self.state = state
            return state

    def task(self, task="A"):
        return self.state["tasks"][task]

    def test_project_creation_replay_and_collisions(self):
        s = self.state
        self.assertEqual((s["baseline"], s["lead"], s["version"], s["cycle"]),
                         (TARGET, "Cue List | Lead Agent", 0, 1))
        self.assertEqual(s["phase"], "planning")
        original = self.file.read_bytes()
        for name, target in [("Cue List", "other"), ("CON.txt", TARGET),
                             ("bad/folder", TARGET), ("blank", " "),
                             ("placeholder", "[Target Baseline]")]:
            self.run_cli("init", self.parent, name, target, fail=True)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(self.run_cli("show", self.project), s)
        self.assertEqual(list(self.parent.iterdir()), [self.project])

    def test_plan_precedes_work_and_agent_ids_are_unique(self):
        self.change(assign(), fail=True)
        self.change(dict(PLAN, goals={"overall": "only"}), fail=True)
        self.change(PLAN, assign(), use_file=True)
        for candidate in (assign(), dict(assign("B"), worker="a-s"),
                          dict(assign("B"), worker="B-S"),
                          dict(assign("B"), soft=" Cue List | Lead Agent ")):
            self.change(candidate, fail=True)
        self.change(submit(), review(verdict="UNDECIDED", hard="a-w", eta_s=9), fail=True)
        self.change(submit(), review(), assign("B"))
        self.change(dict(assign("C"), worker="A-W"), fail=True)

    def test_soft_fail_repair_and_stale_events(self):
        self.change(PLAN, assign())
        self.change(submit(by="A-S"), fail=True)
        self.change(submit())
        for candidate in (submit(), review(by="A-W"), review(version="older"),
                          review(evidence="   "), review(verdict="OK")):
            self.change(candidate, fail=True)
        self.change(review(verdict="FAIL", eta_s=20))
        self.assertEqual((self.task()["phase"], self.task()["attempt"]), ("worker", 2))
        self.change(submit(), fail=True)
        self.change(submit(attempt=2, version="v2"))
        self.change(review(attempt=2, version="v1"), fail=True)
        self.change(review(attempt=2, version="v2"))
        self.assertEqual(self.task()["phase"], "passed")
        self.change(review(attempt=2, version="v2"), fail=True)

    def test_hard_escalation_continue_then_replacement(self):
        self.change(PLAN, assign(), submit(),
                    review(verdict="UNDECIDED", hard="H1", eta_s=10))
        self.assertEqual(self.task()["phase"], "hard")
        self.change(review(), fail=True)
        self.change(review(by="H1", verdict="UNDECIDED"))
        self.assertEqual(self.task()["phase"], "lead")
        self.assertIsNone(self.state["next_wake_utc"])
        self.assertIn("Lead", self.state["next_action"])
        self.change(review(by="H1"), fail=True)
        self.change(dict(op="continue", id="A", attempt=1, reason="different check", eta_s=6),
                    submit(attempt=2))
        self.change(review(attempt=2, verdict="UNDECIDED", hard="H1", eta_s=7), fail=True)
        self.change(review(attempt=2, verdict="UNDECIDED", hard="H2", eta_s=7),
                    review(attempt=2, verdict="UNDECIDED", by="H2"))
        replacement = dict(op="replace", id="A", attempt=2, worker="W3", soft="S3",
                           reason="context too long", eta_s=40)
        self.change(dict(replacement, soft="A-S"), fail=True)
        self.change(replacement)
        self.assertEqual((self.task()["attempt"], self.task()["worker"], self.task()["soft"]),
                         (3, "W3", "S3"))
        self.change(submit(attempt=2), fail=True)
        self.change(submit(attempt=3), fail=True)
        self.change(submit(attempt=3, by="W3"),
                    review(attempt=3, by="S3", verdict="UNDECIDED", hard="H3", eta_s=5),
                    review(attempt=3, by="H3"))
        self.assertEqual(self.task()["phase"], "passed")

    def test_hard_fail_restarts_soft(self):
        self.change(PLAN, assign(), submit(),
                    review(verdict="UNDECIDED", hard="H1", eta_s=10),
                    review(verdict="FAIL", by="H1", eta_s=12),
                    submit(attempt=2, version="v2"))
        self.assertEqual(self.task()["phase"], "soft")
        self.change(review(attempt=2, version="v2", by="H1"), fail=True)
        self.change(review(attempt=2, version="v2"))

    def test_earliest_eta_pause_resume_adjustment(self):
        before = datetime.now(timezone.utc).replace(microsecond=0)
        self.change(PLAN, assign(), assign("B", 30))
        wake = datetime.fromisoformat(self.state["next_wake_utc"])
        self.assertGreaterEqual((wake - before).total_seconds(), 30)
        self.assertLessEqual((wake - datetime.now(timezone.utc)).total_seconds(), 30)
        self.assertEqual(self.state["next_wake_utc"], self.task("B")["eta"])
        self.change(dict(op="eta", id="B", attempt=1, eta_s=180))
        self.assertEqual(self.state["next_wake_utc"], self.task()["eta"])
        self.change(dict(op="pause", reason="synthetic pause"))
        self.assertIsNone(self.state["next_wake_utc"])
        self.change(submit(), fail=True)
        self.change(dict(op="resume"), submit(), review())
        self.assertEqual(self.state["next_wake_utc"], self.task("B")["eta"])

    def test_integration_is_required_and_checks_all_goals(self):
        self.change(PLAN)
        self.change(assign("I", integrate=True), fail=True)
        self.change(assign(), assign("B"), submit(), review())
        self.change(assign("I", integrate=True), fail=True)
        self.change(submit("B"), review("B"))
        self.change(sign(), fail=True)
        self.change(assign("I", integrate=True), fail=True)
        self.change(build(), assign("I", integrate=True), submit("I"))
        self.change(assign("C"), fail=True)
        self.change(review("I"), fail=True)
        for checks in ({"overall": "ok"}, dict(CHECKS, parser=""), dict(CHECKS, other="x")):
            self.change(review("I", checks=checks), fail=True)
        self.change(review("I", checks=CHECKS))
        self.assertEqual(self.state["phase"], "awaiting_approval")
        self.assertIsNone(self.state["next_wake_utc"])

    def test_lead_must_build_the_approved_parts(self):
        self.change(PLAN)
        self.change(build(), fail=True)
        self.change(assign(), submit(), review(), assign("B"))
        self.change(build(), fail=True)
        self.change(submit("B"), review("B"))
        self.change(build(by="A-W"), fail=True)
        self.change(build(evidence=""), fail=True)
        self.change(build("release"))
        self.assertEqual(self.state["build"]["revision"], "release")
        self.change(assign("C"), fail=True)
        self.change(assign("I", integrate=True))
        self.change(submit("I", version="v1"), fail=True)
        self.change(submit("I", version="release"))
        self.change(review("I", version="v1", checks=CHECKS), fail=True)
        self.change(review("I", version="release", checks=CHECKS))
        self.assertEqual(self.state["revision"], "release")

    def test_new_build_retires_active_integration(self):
        self.change(*successful_cycle()[:-1])
        self.change(build("v2"))
        self.assertEqual(set(self.state["tasks"]), {"A"})
        self.change(review("I", checks=CHECKS), fail=True)
        self.change(assign("I", integrate=True), fail=True)
        self.change(dict(assign("R", integrate=True), worker="I-W"), fail=True)
        self.change(assign("R", integrate=True), submit("R", version="v2"),
                    review("R", version="v2", checks=CHECKS))
        self.assertEqual(self.state["revision"], "v2")

    def test_reserve_lead_identifier(self):
        self.change(PLAN)
        self.change(dict(assign(), worker="lead"), fail=True)
        self.change(dict(assign(), soft="Lead"), fail=True)

    def test_replan_invalidates_active_results(self):
        self.change(*successful_cycle()[:-1], dict(op="replan", reason="new constraint"))
        self.assertNotIn("build", self.state)
        self.assertEqual(self.state["tasks"], {})
        self.change(PLAN)
        self.change(review(), fail=True)
        self.change(assign(), fail=True)
        self.change(dict(assign("B"), soft="A-S"), fail=True)
        self.change(assign("B"))

    def test_rejection_keeps_choices_and_approval_closes_only_current_revision(self):
        self.change(DECISION, *successful_cycle())
        self.change(sign(user_ref=" "), fail=True)
        self.change(sign(version="wrong"), fail=True)
        self.change(sign("reject", feedback="revise layout"))
        self.assertEqual(self.state["baseline"], TARGET)
        self.assertEqual(self.state["feedback"][0]["feedback"], "revise layout")
        self.assertEqual((self.state["phase"], self.state["cycle"]), ("planning", 2))
        expected = {key: value for key, value in DECISION.items() if key != "op"}
        self.assertEqual(self.state["decisions"], [dict(expected, cycle=1)])
        self.assertFalse(self.state["tasks"])
        self.assertNotIn("build", self.state)
        self.change(*successful_cycle("new-", "v2"))
        self.change(sign(version="v2"), fail=True)
        self.change(sign(cycle=2), fail=True)
        self.change(sign(cycle=2, version="v2"))
        self.assertEqual(self.state["phase"], "approved")
        self.assertIsNone(self.state["next_wake_utc"])
        self.change(PLAN, fail=True)
        self.change(DECISION, fail=True)
        self.assertEqual(self.state, self.run_cli("show", self.project))

    def test_atomic_batch_version_and_input_validation(self):
        self.change(PLAN, assign(), review(), fail=True)
        self.change(PLAN, assign(), use_file=True)
        self.change(submit(), version=0, fail=True)
        for item in ([], None, "unknown", {}, dict(op="none"), dict(assign("B"), eta_s=0),
                     dict(assign("B"), eta_s=True), dict(assign("B"), eta_s=-1)):
            self.change(item, fail=True)
        self.run_cli("apply", self.project, 1, raw=b"{", fail=True)
        self.assertEqual(self.run_cli("show", self.project), self.state)
        self.change(submit(), review())

    def test_lead_can_withdraw_an_unapproved_build(self):
        self.change(*successful_cycle())
        self.change(dict(op="replan", reason="Lead found a regression"))
        self.assertEqual((self.state["phase"], self.state["cycle"]), ("planning", 2))
        self.assertEqual(self.state["feedback"], [])
        for key in ("revision", "checks", "build"):
            self.assertNotIn(key, self.state)
        self.change(*successful_cycle("new-"))
        self.change(sign(), fail=True)
        self.change(sign(cycle=2))

    def test_feedback_must_follow_presentation_in_its_own_update(self):
        for op in ("approve", "reject"):
            with self.subTest(op=op):
                self.change(*successful_cycle(), sign(op), fail=True)
        self.change(*successful_cycle())
        self.assertEqual(self.state["phase"], "awaiting_approval")
        self.change(DECISION, sign(), fail=True)
        self.change(sign())
        self.assertEqual(self.state["phase"], "approved")

    def test_bool_attempt_is_not_integer_one(self):
        self.change(PLAN, assign())
        self.change(submit(attempt=True), fail=True)

    def test_bool_cycle_is_not_integer_one(self):
        self.change(*successful_cycle())
        self.change(sign(cycle=True), fail=True)

    def test_invalid_unicode_does_not_block_later_commits(self):
        self.change(dict(DECISION, question=chr(0xd800)), fail=True)
        self.change(PLAN)


if __name__ == "__main__":
    unittest.main(verbosity=2)
