"""Exercise scoped rework through the ledger without a live workspace or agents."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace
import unittest


DEFAULT = Path(__file__).resolve().parents[1] / "genstack/scripts/genstack.py"
SCRIPT = Path(os.environ.get("GENSTACK_SCRIPT", DEFAULT)).resolve()
sys.path.insert(0, str(SCRIPT.parent))
try:
    ledger = SimpleNamespace(**runpy.run_path(str(SCRIPT)))
finally:
    sys.path.pop(0)

AT = datetime(2026, 1, 1, tzinfo=timezone.utc)
PLAN = dict(op="plan", roadmap="Parse and format",
            acceptance=dict(overall=dict(method="visual", reject="Body text overlaps headings"),
                            data="technical", style="technical", layout="technical"), goals=dict(
    overall="Render a report", data="Preserve order", style="Readable headings", layout="One page"))
REPLAN = dict(op="replan", reason="Revise parser", changed=["A"])
REVISION = dict(PLAN, retest={"1": ["overall"]})
REJECT = dict(op="reject", revision="v1", cycle=1, user_ref="reply", feedback="Revise parser")


def assignment(key, *deps, **kwargs):
    event = dict(op="assign", id=key, goal="work on " + key, worker=key + "-W", soft=key + "-S",
                 eta_s=20, depends_on=list(deps), inputs=key + ".txt@1", checks="compare@2",
                 goal_refs=[{"D": "style", "E": "layout"}.get(key[0], "data")])
    return dict(event, **kwargs)


def proof(key):
    return dict(revision=key + "-1", inputs=key + ".txt@1", checks="compare@2",
                evidence="Verified artifact and fixture digests")


def build(revision="v1"):
    return dict(op="build", by="orchestrator", revision=revision, evidence="Reopened report")


def integration(key):
    return dict(op="integrate", id=key, goal="Open report", worker=key + "-W",
                soft=key + "-S", eta_s=30)


class Rework(unittest.TestCase):
    def setUp(self):
        self.state = ledger.create("Report", "Make a report", "launcher")
        ledger.bind(self.state, "project-thread")
        self.apply(PLAN)

    def apply(self, *events):
        state = deepcopy(self.state)
        for event in events:
            ledger.apply(state, event, AT)
        self.state = ledger.load_checkpoint(json.dumps(state).encode())[0]

    def denied(self, *events):
        with self.assertRaises(ValueError):
            self.apply(*events)

    def passed(self, key, *deps, hard=False, revision=None, **kwargs):
        assign = integration(key) if revision else assignment(key, *deps, **kwargs)
        record = dict(id=key, revision=revision or key + "-1", attempt=1)
        submit = dict(record, op="submit", by=key + "-W", evidence="Opened fixture", eta_s=10)
        review = dict(record, op="review", by=key + "-S", evidence="Confirmed result", verdict="PASS")
        if revision:
            submit["observations"] = dict(overall=dict(method="visual", verdict="PASS",
                                                       source=revision, observed="No overlapping text."))
            review["checks"] = {g: dict(verdict="PASS", observed="Checked " + g)
                                for g in self.state["goals"]}
            review["checks"]["overall"] = dict(method="visual", verdict="PASS", source=revision,
                                               observed="Heading stays separate on a small page.",
                                               challenge="Tested the narrowest supported page size.")
        self.apply(assign, submit)
        if hard:
            self.apply(dict(review, verdict="UNDECIDED", hard=key + "-H", eta_s=10))
            review["by"] = key + "-H"
        self.apply(review)
        if revision:
            final = dict(overall=dict(method="visual", source=revision, verdict="PASS",
                                      observed="No collisions at 200% zoom.",
                                      challenge="Enlarged the print preview."))
            self.apply(dict(record, op="challenge", by=key + "-F", eta_s=10),
                       dict(review, by=key + "-F", checks=final))

    def graph(self):
        self.passed("A")
        self.passed("B", "A")
        self.passed("C", "B")
        self.passed("D", hard=True)
        self.passed("E", "D")
        return {k: proof(k) for k in "ABCDE"}

    def test_rejection_rebuilds_changed_branch_and_rechecks_every_goal(self):
        reuse = self.graph()
        self.apply(build())
        self.passed("I", revision="v1")
        self.apply(dict(REJECT, changed=["A"]))
        self.assertEqual(self.state["cycle"], 2)
        self.assertEqual(self.state["feedback"][-1]["feedback"], "Revise parser")
        self.assertEqual(self.state["tasks"], {})
        for key in ("revision", "checks", "build", "approval"):
            self.assertNotIn(key, self.state)
        self.apply(dict(REVISION, reuse=reuse))
        self.assertEqual(set(self.state["tasks"]), {"D", "E"})
        self.assertEqual(self.state["tasks"]["D"]["reviewed_by"], "hard")
        self.assertEqual(self.state["tasks"]["D"]["reuse"], proof("D"))
        self.assertEqual(self.state["rework"]["pending"], ["A", "B", "C"])
        self.denied(build("v2"))
        self.denied(assignment("A", replaces="A"))
        self.denied(assignment("A2", replaces="A", soft="A-S"))
        self.denied(assignment("A2", replaces="D"))
        self.denied(assignment("B2", replaces="B"))
        self.passed("A2", replaces="A")
        self.denied(assignment("AA", replaces="A"))
        self.denied(assignment("B2", "D", replaces="B"))
        self.passed("B2", "A2", replaces="B")
        self.denied(build("v2"))
        self.passed("C2", "B2", replaces="C")
        self.denied(integration("I2"))
        self.apply(build("v2"))
        self.denied(integration("I"))
        self.denied(dict(integration("I2"), worker="I-W"))
        self.denied(dict(integration("I2"), replaces="D"))
        self.passed("I2", revision="v2")
        self.assertEqual(self.state["phase"], "awaiting_approval")
        self.denied(dict(op="approve", cycle=1, revision="v1", user_ref="reply"))
        self.apply(dict(op="approve", cycle=2, revision="v2", user_ref="new reply"))
        self.assertEqual(self.state["phase"], "approved")
        for field in ("revision", "goal_refs", "criteria_sha256"):
            stale = deepcopy(self.state)
            del stale["tasks"]["D"][field]
            with self.assertRaises(ValueError):
                ledger.check_candidate(stale)
        self.state["goals"]["style"] = "New heading specification"
        with self.assertRaises(ValueError):
            ledger.check_candidate(self.state)

    def test_replacement_needs_fresh_inputs_and_checks(self):
        self.passed("A")
        self.apply(REPLAN, PLAN)
        missing = {k: v for k, v in assignment("A2", replaces="A").items()
                   if k not in ("goal_refs", "depends_on", "inputs", "checks")}
        self.denied(missing)
        self.passed("A2", replaces="A")
        del self.state["tasks"]["A2"]["checks"]
        self.denied(build("v2"))

    def test_replanning_twice_keeps_unfinished_replacements_and_resolved_edges(self):
        self.graph()
        self.apply(REPLAN, dict(PLAN, reuse={"D": proof("D"), "E": proof("E")}))
        self.passed("A2", replaces="A")
        self.apply(dict(REPLAN, changed=["E"]), dict(PLAN, reuse={"A2": proof("A2"), "D": proof("D")}))
        scope = self.state["rework"]
        self.assertEqual(set(scope["pending"]), {"B", "C", "E"})
        self.assertEqual(set(scope["kept"]), {"A2", "D"})
        self.assertEqual(scope["dependencies"]["B"], ["A2"])
        self.passed("E2", "D", replaces="E")
        self.denied(build())
        self.passed("B2", "A2", replaces="B")
        self.passed("C2", "B2", replaces="C")
        self.apply(build())

    def test_invalid_or_unready_dependencies_and_incomplete_metadata(self):
        self.apply(assignment("A"))
        self.denied(assignment("B", "A"))
        for fields in (dict(depends_on="A"), dict(depends_on=["A", "A"]), dict(depends_on=[{}]),
                       dict(goal_refs=[]), dict(goal_refs=["other"]), dict(goal_refs=["overall"]),
                       dict(inputs=" "), dict(checks={}), dict(replaces="A")):
            self.denied(assignment("B", **fields))
        self.denied(assignment("B", "B"))
        self.denied(assignment("B", "missing"))
        self.apply(REPLAN, dict(PLAN, reuse={"A": proof("A")}))
        self.assertEqual(self.state["tasks"], {})

    def test_no_implicit_reuse_and_no_integration_carryover(self):
        reuse = self.graph()
        self.apply(build(), integration("I"))
        for changed in ("A", [], ["I"], ["missing"], ["A", "A"], [None]):
            self.denied(dict(REPLAN, changed=changed))
        self.apply(REPLAN)
        self.denied(dict(PLAN, reuse={"I": proof("I")}))
        self.apply(PLAN)
        self.assertEqual(self.state["tasks"], {})
        self.assertEqual(set(self.state["rework"]["pending"]), set(reuse))
        self.denied(build())

    def test_unscoped_rejection_revokes_all_passes(self):
        reuse = self.graph()
        self.apply(build())
        self.passed("I", revision="v1")
        self.apply(REJECT)
        self.denied(dict(REVISION, reuse=reuse))
        self.apply(REVISION)
        self.assertEqual(self.state["tasks"], {})
        self.assertNotIn("rework", self.state)

    def test_legacy_or_incomplete_evidence_falls_back_to_full_rework(self):
        reuse = self.graph()
        original = deepcopy(self.state)
        for field in ("depends_on", "dependency_revisions", "goal_refs", "checks", "inputs",
                      "revision", "evidence", "finding", "reviewed_by", "verdict"):
            with self.subTest(field=field):
                self.state = deepcopy(original)
                del self.state["tasks"]["D"][field]
                self.apply(REPLAN, dict(PLAN, reuse=reuse))
                self.assertEqual(self.state["tasks"], {})
                self.assertEqual(set(self.state["rework"]["pending"]), set(reuse))
        self.state = original
        self.apply(REPLAN, dict(PLAN, reuse=dict(reuse, E=dict(proof("E"), evidence=""))))
        self.assertEqual(self.state["tasks"], {})

    def test_mismatched_inputs_checks_revision_or_goal_invalidate_dependents(self):
        reuse = self.graph()
        original = deepcopy(self.state)
        for field in ("inputs", "checks", "revision"):
            with self.subTest(field=field):
                self.state = deepcopy(original)
                reuse_d = dict(reuse, D=dict(proof("D"), **{field: "changed"}))
                self.apply(REPLAN, dict(PLAN, reuse=reuse_d))
                self.assertEqual(self.state["tasks"], {})
        for goal, kept in (("layout", {"D"}), ("style", set()), ("overall", set()), ("data", {"D", "E"})):
            with self.subTest(goal=goal):
                self.state = deepcopy(original)
                self.apply(REPLAN, dict(PLAN, reuse=reuse, goals=dict(PLAN["goals"], **{goal: "new"})))
                self.assertEqual(set(self.state["tasks"]), kept)
        self.state = original
        self.apply(REPLAN, dict(PLAN, reuse={"E": proof("E")}))
        self.assertEqual(self.state["tasks"], {})

    def test_changed_acceptance_test_invalidates_affected_passes(self):
        reuse = self.graph()
        criteria = dict(PLAN["acceptance"], style=dict(method="visual", reject="Missing heading"))
        self.apply(REPLAN, dict(PLAN, acceptance=criteria, reuse=reuse))
        self.assertFalse(self.state["rework"]["kept"])

    def test_dependency_revisions_must_survive_the_checkpoint(self):
        reuse = self.graph()
        self.state["tasks"]["E"]["dependency_revisions"]["D"] = "stale"
        self.apply(REPLAN, dict(PLAN, reuse=reuse))
        self.assertEqual(self.state["tasks"], {})

    def test_named_reuse_is_independent_of_record_order(self):
        self.passed("A")
        self.passed("Z")
        self.passed("B", "Z")
        self.apply(REPLAN)
        self.state = json.loads(json.dumps(self.state, sort_keys=True))
        self.apply(dict(PLAN, reuse={"B": proof("B"), "Z": proof("Z")}))
        self.assertEqual(set(self.state["tasks"]), {"B", "Z"})
        self.assertEqual(self.state["rework"]["pending"], ["A"])


if __name__ == "__main__":
    unittest.main()
