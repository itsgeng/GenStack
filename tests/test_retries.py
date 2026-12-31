"""Exercise the branch limits through the public CLI, including atomic batches."""
import json

if __package__:
    from .test_ledger import CHECKS, PLAN, LedgerFixture, assign, build, final_review, integration_submit, review, submit
else:
    from test_ledger import CHECKS, PLAN, LedgerFixture, assign, build, final_review, integration_submit, review, submit


def replace(attempt, reason):
    return dict(op="replace", id="A", attempt=attempt, reason=reason, eta_s=20,
                worker=f"W{attempt}", soft=f"S{attempt}")


def uncertain(attempt):
    hard = f"H{attempt}"
    return [submit(attempt=attempt),
            review(attempt=attempt, verdict="UNDECIDED", hard=hard, eta_s=10),
            review(attempt=attempt, verdict="UNDECIDED", by=hard)]


class Retries(LedgerFixture):
    def setUp(self):
        super().setUp()
        self.state = self.run_cli("bind", self.project, 0)

    def expect_decision(self, attempt, action):
        task = self.state["tasks"]["A"]
        self.assertEqual((task["phase"], task["attempt"], task["eta"]), ("lead", attempt, None))
        self.assertEqual(task["retry_action"], action)
        self.assertTrue(task["retry_reason"])
        self.assertEqual(self.state["phase"], "working")
        if len(self.state["tasks"]) == 1:
            self.assertIsNone(self.state["next_wake_utc"])

    def test_repeated_finding_stops_only_that_pair(self):
        self.change(PLAN, assign(), assign("B"), submit(),
                    review(verdict="FAIL", evidence="Missing cue", eta_s=15))
        self.change(submit(attempt=2, evidence=" FIXTURE  run "), fail=True)
        self.change(submit(attempt=2, version="v2", evidence="Two cues"),
                    review(attempt=2, version="v2", verdict="FAIL", evidence="missing  CUE", eta_s=15))
        self.expect_decision(2, "replace")
        self.change(dict(op="continue", id="A", attempt=2, reason="Parse by row", eta_s=20), fail=True)
        self.change(replace(2, "exercise A"), fail=True)
        self.change(replace(2, "Missing cue"), fail=True)
        self.change(submit("B"), review("B"))
        self.assertEqual(self.state["tasks"]["B"]["phase"], "passed")
        self.change(build(), fail=True)
        self.change(replace(2, "Parse by row"))
        self.assertNotIn("retry_action", self.state["tasks"]["A"])
        self.change(submit(attempt=3, by="W2"), fail=True)  # Even the first rejected receipt.
        self.change(submit(attempt=3, by="W2", version="v3", evidence="All cues match"),
                    review(attempt=3, by="S2", version="v3"), build())

    def test_same_worker_evidence_even_after_revision_and_finding_change(self):
        self.change(PLAN, assign(), submit(),
                    review(verdict="UNDECIDED", hard="H", eta_s=10),
                    review(by="H", verdict="FAIL", evidence="Bad heading", eta_s=20),
                    submit(attempt=2, version="v2"),
                    review(attempt=2, version="v2", verdict="FAIL", evidence="Bad label", eta_s=20))
        self.expect_decision(2, "replace")
        self.change(replace(2, "Read the source labels"),
                    submit(attempt=3, by="W2", version="v3"),
                    review(attempt=3, by="S2", version="v3", verdict="FAIL", eta_s=20),
                    submit(attempt=4, by="W2", version="v4"),
                    review(attempt=4, by="S2", version="v4", verdict="FAIL", eta_s=20))
        self.expect_decision(4, "replace")
        self.change(replace(4, "read the   source labels"), fail=True)
        self.change(replace(4, "Compare raw timestamps"))

    def test_old_checkpoint_keeps_last_failed_receipt(self):
        self.change(PLAN, assign(), submit(), review(verdict="FAIL", eta_s=10))
        old = json.loads(self.file.read_bytes())
        del old["tasks"]["A"]["retry"], old["max_attempts"]
        self.file.write_bytes(json.dumps(old).encode())
        self.change(submit(attempt=2), fail=True)
        self.change(submit(attempt=2, version="v2", evidence="New test"),
                    review(attempt=2, version="v2", verdict="FAIL", eta_s=10))
        self.expect_decision(2, "replace")

    def test_inconclusive_reviews_require_a_new_pair_and_approach(self):
        again = dict(op="continue", id="A", attempt=1, reason="Compare bytes", eta_s=20)
        self.change(PLAN, assign(), *uncertain(1), again, *uncertain(2))
        self.expect_decision(2, "replace")
        self.change(dict(again, attempt=2, reason="Trace parser"), fail=True)
        self.change(replace(2, "  compare  BYTES "), fail=True)
        self.change(replace(2, "Trace parser"))
        self.change(replace(3, "Compare bytes"), fail=True)
        self.change(submit(attempt=3, by="W2"), review(attempt=3, by="S2"))
        self.assertEqual(self.state["tasks"]["A"]["phase"], "passed")

    def test_distinct_failures_retire_each_pair_then_exhaust_branch(self):
        self.change(PLAN, assign())
        self.assertEqual(self.state["max_attempts"], 6)
        for n in range(1, 7):
            worker, soft = ("A-W", "A-S") if n <= 3 else ("W3", "S3")
            self.change(submit(attempt=n, by=worker, version=str(n), evidence=f"Probe {n}"),
                        review(attempt=n, by=soft, version=str(n), verdict="FAIL",
                               evidence=f"Defect {n}", eta_s=10))
            if n == 3:
                self.expect_decision(3, "replace")
                self.change(replace(3, "Test against source audio"))
        self.expect_decision(6, "replan")
        self.change(dict(op="pause", reason="Missing source"), dict(op="resume"))
        self.expect_decision(6, "replan")
        self.change(replace(6, "New fixture"), fail=True)
        self.change(dict(op="continue", id="A", attempt=6, reason="Trace", eta_s=10), fail=True)
        self.change(review(attempt=6, by="S3", version="6"), fail=True)

    def test_replacements_use_attempts_and_last_attempt_can_pass(self):
        self.change(dict(PLAN, max_attempts=3), assign(),
                    replace(1, "Trace parser"), replace(2, "Instrument writer"))
        self.change(replace(3, "Test both"), fail=True)
        self.change(submit(attempt=3, by="W2"), review(attempt=3, by="S2"))
        self.assertEqual(self.state["tasks"]["A"]["phase"], "passed")

    def test_lower_limit_survives_replan_and_blocks_inconclusive_retries(self):
        for bad in (None, True, 0, -1, 2.5, "4", 7):
            self.change(dict(PLAN, max_attempts=bad), fail=True)
        self.change(dict(PLAN, max_attempts=1), dict(op="replan", reason="New fixture"),
                    PLAN, assign(), *uncertain(1))
        self.expect_decision(1, "replan")
        self.change(replace(1, "New test"), fail=True)

    def test_integration_repair_needs_fresh_evidence_on_the_exact_build(self):
        self.change(PLAN, assign(), submit(), review(), build(), assign("I", integrate=True),
                    integration_submit("I"), review("I", verdict="FAIL", evidence="Test incomplete", eta_s=10))
        self.change(integration_submit("I", attempt=2), fail=True)
        self.change(integration_submit("I", attempt=2, version="v2", evidence="Additional tests"), fail=True)
        self.change(integration_submit("I", attempt=2, evidence="Additional tests"),
                    review("I", attempt=2, checks=CHECKS), *final_review(attempt=2))
        self.assertEqual(self.state["phase"], "awaiting_approval")
