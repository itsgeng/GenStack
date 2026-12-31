"""Black-box ledger tests with disposable fixtures and synthetic sign-off.

Run with Python 3.9+ from a writable checkout. GENSTACK_SCRIPT can point to
an alternate ledger script. No live agents or external services are used.
"""
from datetime import datetime, timezone
import hashlib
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
LAUNCHER = "fixture-launcher"
ORCHESTRATOR = "fixture-orchestrator"
TARGET = "Render a local cue list.\nKeep all case and punctuation."
PLAN = dict(op="plan", roadmap="parse, render, integrate",
            goals={"overall": "consistent cue list", "parser": "preserve spelling"},
            acceptance={"overall": dict(method="visual", reject="A label is clipped"), "parser": "technical"})
DECISION = dict(op="decision", question="How to display labels?", choice="Raw labels",
                alternatives="Quoted labels make whitespace explicit", why="Keep labels readable")
CHECKS = {"overall": dict(method="visual", verdict="PASS", source="cue list at 320px",
                          observed="The long title wraps and the time stays visible.",
                          challenge="Resized until the longest title wrapped to three lines."),
          "parser": dict(verdict="PASS", observed="preserved 12/12 labels")}


def assign(task="A", seconds=90, integrate=False):
    return dict(op="integrate" if integrate else "assign", id=task, goal="exercise " + task,
                worker=task + "-W", soft=task + "-S", eta_s=seconds)


def submit(task="A", attempt=1, version="v1", **changes):
    return dict(dict(op="submit", id=task, by=task + "-W", attempt=attempt, revision=version,
                     evidence="fixture run", eta_s=15), **changes)


def integration_submit(task, **changes):
    outcome = dict(method="visual", verdict="PASS", source="cue list at 480px",
                   observed="All 12 labels fit with their timestamps.")
    return submit(task, observations={"overall": outcome}, **changes)


def review(task="A", attempt=1, version="v1", verdict="PASS", **changes):
    return dict(dict(op="review", id=task, by=task + "-S", attempt=attempt,
                     revision=version, verdict=verdict, evidence="review fixture"), **changes)


def build(version="v1", **changes):
    return dict(dict(op="build", by="orchestrator", revision=version,
                     evidence="Orchestrator assembled the parts and ran a smoke test"), **changes)


def sign(op="approve", cycle=1, version="v1", **changes):
    return dict(dict(op=op, cycle=cycle, revision=version, user_ref="synthetic-response"), **changes)


def final_review(task="I", version="v1", attempt=1):
    reviewer = task + "-final"
    start = dict(op="challenge", by=reviewer, id=task, attempt=attempt, revision=version, eta_s=60)
    checks = dict(overall=dict(method="visual", source="print preview", verdict="PASS",
                               observed="Start and end times remain visible on all pages.",
                               challenge="Increased font size at the narrowest width."))
    return [start, review(task, version=version, attempt=attempt, by=reviewer, checks=checks)]


def successful_cycle(prefix="", version="v1"):
    task, verify = prefix + "A", prefix + "I"
    return [PLAN, assign(task), submit(task, version=version), review(task, version=version),
            build(version), assign(verify, integrate=True), integration_submit(verify, version=version),
            review(verify, version=version, checks=CHECKS), *final_review(verify, version)]


class LedgerFixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="genstack-test-", dir=str(TEST_DIR))
        self.addCleanup(self.tmp.cleanup)
        self.parent = Path(self.tmp.name)
        self.project = self.parent / "Cue List"
        self.file = self.project / ".genstack" / "state.json"
        self.state = self.run_cli("init", self.parent, self.project.name, TARGET, actor=LAUNCHER)

    def run_cli(self, *args, raw=None, fail=False, actor=ORCHESTRATOR):
        env = dict(os.environ, TMP=str(self.parent), TEMP=str(self.parent), PYTHONUTF8="1")
        if actor is None:
            env.pop("CODEX_THREAD_ID", None)
        else:
            env["CODEX_THREAD_ID"] = actor
        result = subprocess.run([sys.executable, "-B", str(CLI), *map(str, args)],
                                cwd=self.parent, input=raw, capture_output=True, timeout=10, env=env)
        if fail:
            self.assertNotEqual(result.returncode, 0, f"Accepted {args} {raw!r}")
            self.assertTrue(result.stderr)
            self.assertNotIn(b"Traceback", result.stderr)
            return
        self.assertEqual(result.returncode, 0, f"{args}: {result.stderr!r}")
        return json.loads(result.stdout)

    def use_legacy_title(self):
        state = json.loads(self.file.read_bytes())
        state["lead"] = "Cue List | Lead Agent"
        state["used"].remove("orchestrator")
        state["used"].remove("cue list | orchestrator")
        self.file.write_bytes(json.dumps(state).encode())

    def change(self, *events, fail=False, version=None, use_file=False, actor=ORCHESTRATOR):
        if version is None:
            version = self.state["version"]
        raw = json.dumps(events[0] if len(events) == 1 else events).encode()
        args = ["apply", self.project, version, "--full"]
        if use_file:
            path = self.parent / "batch.json"
            path.write_bytes(b"\xef\xbb\xbf" + raw)
            args.extend(["--file", path])
            raw = None
        previous = self.file.read_bytes()
        state = self.run_cli(*args, raw=raw, fail=fail, actor=actor)
        if fail:
            self.assertEqual(self.file.read_bytes(), previous)
        else:
            self.assertEqual(state["version"], version + 1)
            self.assertEqual((state["launcher_id"], state["thread_id"]), (LAUNCHER, ORCHESTRATOR))
            self.state = state
            return state


class Launch(LedgerFixture):
    def test_project_creation_replay_and_collisions(self):
        s = self.state
        self.assertEqual((s["baseline"], s["lead"], s["version"], s["cycle"]),
                         (TARGET, "Cue List | Orchestrator", 0, 1))
        self.assertEqual((s["phase"], s["launcher_id"], s["thread_id"]),
                         ("launching", LAUNCHER, None))
        original = self.file.read_bytes()
        for name, target in [("Cue List", "other"), ("CON.txt", TARGET),
                             ("bad/folder", TARGET), ("blank", " "),
                             ("placeholder", "[Target Baseline]")]:
            self.run_cli("init", self.parent, name, target, fail=True)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(self.run_cli("show", self.project, actor=None), s)
        self.assertEqual(self.file.read_bytes(), original)
        self.assertEqual(list(self.parent.iterdir()), [self.project])

    def test_existing_reservation_binds_once_under_its_original_title(self):
        self.use_legacy_title()
        original = self.file.read_bytes()
        shown = self.run_cli("show", self.project, actor=LAUNCHER)
        self.assertEqual(shown["lead"], "Cue List | Lead Agent")
        self.assertEqual(self.file.read_bytes(), original)
        bound = self.run_cli("bind", self.project, 0)
        self.assertEqual((bound["lead"], bound["thread_id"]), (shown["lead"], ORCHESTRATOR))
        self.run_cli("bind", self.project, 1, actor="another-thread", fail=True)
        self.assertEqual(self.run_cli("show", self.project), bound)

    def test_bind_requires_a_distinct_thread_and_current_version(self):
        self.change(PLAN, fail=True)
        self.change(DECISION, actor=LAUNCHER, fail=True)
        original = self.file.read_bytes()
        for actor, version in ((None, 0), (LAUNCHER, 0), (LAUNCHER.upper(), 0), (ORCHESTRATOR, 1)):
            self.run_cli("bind", self.project, version, actor=actor, fail=True)
            self.assertEqual(self.file.read_bytes(), original)
        s = self.run_cli("bind", self.project, 0)
        self.assertEqual((s["phase"], s["version"], s["launcher_id"], s["thread_id"]),
                         ("planning", 1, LAUNCHER, ORCHESTRATOR))
        bound = self.file.read_bytes()
        for actor in (ORCHESTRATOR, "another-thread"):
            self.run_cli("bind", self.project, 1, actor=actor, fail=True)
            self.assertEqual(self.file.read_bytes(), bound)
        self.assertEqual(self.run_cli("show", self.project, actor=LAUNCHER), s)

    def test_explicit_ids_only_supply_missing_thread_identity(self):
        init = ("init", self.parent, "Fallback", TARGET)
        self.run_cli(*init, actor=None, fail=True)
        self.run_cli(*init, "--launcher-id", LAUNCHER, actor="other", fail=True)
        s = self.run_cli(*init, "--launcher-id", LAUNCHER, actor=None)
        self.assertEqual(s["launcher_id"], LAUNCHER)
        project = self.parent / "Fallback"
        self.run_cli("bind", project, 0, "--thread-id", ORCHESTRATOR, actor=LAUNCHER, fail=True)
        s = self.run_cli("bind", project, 0, "--thread-id", ORCHESTRATOR, actor=None)
        self.assertEqual(s["thread_id"], ORCHESTRATOR)
        args = ("apply", project, 1, "--thread-id", ORCHESTRATOR)
        raw = json.dumps(PLAN).encode()
        self.run_cli(*args, raw=raw, actor="other", fail=True)
        self.assertEqual(self.run_cli(*args, raw=raw, actor=None)["version"], 2)


class Ledger(LedgerFixture):
    def setUp(self):
        super().setUp()
        self.state = self.run_cli("bind", self.project, 0)

    def task(self, task="A"):
        return self.state["tasks"][task]

    def test_dashboard_starts_on_bind_and_follows_revision_cycles(self):
        folder = self.file.parent
        self.assertEqual(self.state["phase"], "planning")
        self.assertEqual(self.state["dashboard"], dict(status="pending", agent=None, effort="low"))
        self.assertTrue((folder / "dashboard.html").is_file())
        self.assertIn(b'"phase":"planning"', (folder / "dashboard-data.js").read_bytes())
        start = dict(op="dashboard", status="starting", agent="viewer")
        self.change(dict(start, status="offered"), fail=True)
        self.change(dict(start, status="declined"), fail=True)
        self.change(dict(start, effort="max"), fail=True)
        self.change(start)
        self.change(dict(start, status="ready"))
        self.change(PLAN)
        self.change(dict(assign(), worker="viewer"), fail=True)
        self.change(assign())
        self.assertEqual(self.state["dashboard"]["effort"], "low")
        self.assertIn("Agent", (folder / "dashboard.html").read_text(encoding="utf-8"))
        data = folder / "dashboard-data.js"
        sample = data.read_bytes()
        self.assertIn(b'"worker":"A-W"', sample)
        self.assertNotIn(b'fixture-orchestrator', sample)
        self.change(submit())
        self.assertNotEqual(sample, data.read_bytes())
        self.change(review(), build(), assign("I", integrate=True), integration_submit("I"),
                    review("I", checks=CHECKS), *final_review())
        self.assertIn(b'"phase":"awaiting_approval"', data.read_bytes())
        self.change(sign("reject"))
        self.assertIn(b'"cycle":2', data.read_bytes())
        self.assertIn(b'"tasks":[]', data.read_bytes())
        self.assertEqual(self.state["dashboard"]["agent"], "viewer")

    def test_worker_levels_and_milestones(self):
        for bad in ([], ["   "], "string"):
            self.change(dict(PLAN, milestones=bad), fail=True)
        self.change(dict(PLAN, milestones=["Code", "Verify"]))
        for bad in (-1, 2, True):
            self.change(dict(op="milestone", step=bad), fail=True)
        self.change(dict(op="milestone", step=1))
        self.assertEqual(self.state["step"], 1)
        for bad in ("low", "medium", "extra-high", "ultra", ""):
            self.change(dict(assign(), effort=bad), fail=True)
        self.change(assign(), dict(assign("B"), effort="xhigh"), dict(assign("C"), effort="max"))
        self.assertEqual([self.task(k)["effort"] for k in "ABC"], ["high", "xhigh", "max"])
        self.change(submit())
        self.change(review(verdict="UNDECIDED", hard="H", hard_effort="low", eta_s=30), fail=True)
        self.change(review(verdict="UNDECIDED", hard="H", hard_effort="max", eta_s=30))
        self.assertEqual(self.task()["hard_effort"], "max")
        self.change(review(by="H", verdict="UNDECIDED"))
        self.change(dict(op="replace", id="A", attempt=1, worker="fresh", soft="check",
                         effort="xhigh", reason="different approach", eta_s=12))
        self.assertEqual(self.task()["effort"], "xhigh")
        self.assertNotIn("hard_effort", self.task())

    def test_old_escalation_resumes_in_place_and_accepts_queued_build(self):
        self.change(PLAN, assign(), submit(), review(verdict="UNDECIDED", hard="H", eta_s=5),
                    review(by="H", verdict="UNDECIDED"))
        self.use_legacy_title()
        before = self.file.read_bytes()
        shown = self.run_cli("show", self.project)
        self.assertIn("Orchestrator", shown["next_action"])
        self.run_cli("bind", self.project, shown["version"], actor="new-thread", fail=True)
        self.assertEqual(self.file.read_bytes(), before)
        for agent in ("Orchestrator", "Cue List | Orchestrator", "Cue List | Lead Agent"):
            self.change(dict(assign("B"), worker=agent), fail=True)
        self.change(dict(op="continue", id="A", attempt=1, reason="retry", eta_s=5),
                    submit(attempt=2), review(attempt=2), build(by="lead"))
        saved = json.loads(self.file.read_bytes())
        self.assertEqual(saved["history"][:-1], json.loads(before)["history"])
        self.assertEqual(saved["history"][-1]["events"][-1]["by"], "lead")
        self.assertEqual(self.state["lead"], shown["lead"])
        self.change(build("v2"))

    def test_preexisting_worker_keeps_its_id_without_becoming_the_builder(self):
        self.use_legacy_title()
        old = json.loads(self.file.read_bytes())
        old["used"].append("orchestrator")
        old.update(phase="working", goals=PLAN["goals"], roadmap=PLAN["roadmap"],
                   task_ids=["A"], tasks={"A": dict(worker="Orchestrator", soft="A-S", goal="test",
                                                    phase="worker", attempt=1, integration=False,
                                                    eta="2025-01-01T00:00:00Z")})
        old["used"].append("a-s")
        self.file.write_bytes(json.dumps(old).encode())
        self.change(submit(by="Orchestrator"), review())
        self.change(build(), fail=True)
        legacy_checks = dict(overall="Local playback matched", parser="Preserved 12/12 labels")
        self.change(build(by="lead"), assign("I", integrate=True), submit("I"),
                    review("I", checks=legacy_checks))
        self.change(sign())
        self.assertEqual(self.run_cli("show", self.project), self.state)
        self.assertEqual(self.task()["worker"], "Orchestrator")
        self.change(PLAN, fail=True)

    def test_only_bound_thread_can_apply(self):
        for actor in (None, LAUNCHER, "another-thread"):
            self.change(PLAN, actor=actor, fail=True)
        self.change(PLAN, actor=LAUNCHER, use_file=True, fail=True)
        self.change(PLAN, version=0, fail=True)
        self.change(PLAN)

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
        self.assertIn("Orchestrator", self.state["next_action"])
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
        self.change(build(), assign("I", integrate=True), integration_submit("I"))
        self.change(assign("C"), fail=True)
        self.change(review("I"), fail=True)
        for checks in ({"overall": "ok"}, dict(CHECKS, parser=""), dict(CHECKS, other="x")):
            self.change(review("I", checks=checks), fail=True)
        self.change(review("I", checks=CHECKS), *final_review())
        self.assertEqual(self.state["phase"], "awaiting_approval")
        self.assertIsNone(self.state["next_wake_utc"])

    def test_orchestrator_must_build_the_approved_parts(self):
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
        self.change(integration_submit("I", version="v1"), fail=True)
        self.change(integration_submit("I", version="release"))
        self.change(review("I", version="v1", checks=CHECKS), fail=True)
        self.change(review("I", version="release", checks=CHECKS), *final_review(version="release"))
        self.assertEqual(self.state["revision"], "release")

    def test_local_build_requires_file_and_digest_together(self):
        artifact = self.project / "cues.txt"
        artifact.write_bytes(b"opening")
        digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
        self.change(PLAN, assign(), submit(), review())
        self.change(build(file=artifact.name), fail=True)
        self.change(build(sha256=digest), fail=True)

    def test_local_build_rechecks_the_file_at_approval(self):
        artifact = self.project / "cues.txt"
        content = b"opening"
        artifact.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        events = successful_cycle()
        assembly = next(event for event in events if event["op"] == "build")
        assembly.update(file=artifact.name, sha256=digest)
        self.change(*events)
        saved = self.run_cli("show", self.project)["build"]
        self.assertEqual((saved["revision"], saved.get("file"), saved.get("sha256")),
                         ("v1", artifact.name, digest))
        artifact.write_bytes(b"edited")
        self.change(sign(), fail=True)
        artifact.write_bytes(content)
        self.assertEqual(self.change(sign())["phase"], "approved")

    def test_new_build_retires_active_integration(self):
        self.change(*successful_cycle()[:-1])
        self.change(build("v2"))
        self.assertEqual(set(self.state["tasks"]), {"A"})
        self.change(review("I", checks=CHECKS), fail=True)
        self.change(assign("I", integrate=True), fail=True)
        self.change(dict(assign("R", integrate=True), worker="I-W"), fail=True)
        self.change(assign("R", integrate=True), integration_submit("R", version="v2"),
                    review("R", version="v2", checks=CHECKS), *final_review("R", "v2"))
        self.assertEqual(self.state["revision"], "v2")

    def test_reserve_orchestrator_and_legacy_identifiers(self):
        self.change(PLAN)
        for actor in (LAUNCHER, ORCHESTRATOR, "lead", "orchestrator", " Cue List | Orchestrator "):
            self.change(dict(assign(), worker=actor), fail=True)
            self.change(dict(assign(), soft=actor.upper()), fail=True)
            self.change(assign(), submit(), review(verdict="UNDECIDED", hard=actor, eta_s=5),
                        fail=True)

    def test_replan_invalidates_active_results(self):
        self.change(*successful_cycle()[:-1])
        replan = dict(op="replan", reason="new constraint")
        self.change(replan, actor=LAUNCHER, fail=True)
        self.change(replan)
        self.change(PLAN, actor="another-thread", fail=True)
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
        rejection = sign("reject", feedback="revise layout")
        self.change(rejection, actor="another-thread", fail=True)
        self.change(rejection)
        self.change(PLAN, actor=LAUNCHER, fail=True)
        self.assertEqual(self.state["baseline"], TARGET)
        self.assertEqual(self.state["feedback"][0]["feedback"], "revise layout")
        self.assertEqual((self.state["phase"], self.state["cycle"]), ("planning", 2))
        expected = {key: value for key, value in DECISION.items() if key != "op"}
        self.assertEqual(self.state["decisions"], [dict(expected, cycle=1)])
        self.assertFalse(self.state["tasks"])
        self.assertNotIn("build", self.state)
        revised = successful_cycle("new-", "v2")
        revised[0] = dict(PLAN, retest={"1": ["overall"]})
        self.change(*revised)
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
        self.run_cli("apply", self.project, self.state["version"], raw=b"{", fail=True)
        self.assertEqual(self.run_cli("show", self.project), self.state)
        self.change(submit(), review())

    def test_orchestrator_can_withdraw_an_unapproved_build(self):
        self.change(*successful_cycle())
        self.change(dict(op="replan", reason="Orchestrator found a regression"))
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
