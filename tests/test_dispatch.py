"""Check compact reads, isolated branches and host scheduling with synthetic receipts."""
from datetime import datetime, timedelta, timezone
import json
import unittest

if __package__:
    from .test_ledger import (CHECKS, ORCHESTRATOR, PLAN, LedgerFixture, assign, build, final_review, integration_submit, review,
                              sign, submit)
else:
    from test_ledger import (CHECKS, ORCHESTRATOR, PLAN, LedgerFixture, assign, build, final_review, integration_submit, review,
                             sign, submit)


class Dispatch(LedgerFixture):
    def setUp(self):
        super().setUp()
        self.state = self.run_cli("bind", self.project, 0)

    def write(self, *events):
        self.state = self.run_cli("apply", self.project, self.state["version"],
                                  raw=json.dumps(events).encode())
        return self.state

    def wake(self, *args):
        raw = self.file.read_bytes()
        response = self.run_cli("wake", self.project, *args)
        self.assertEqual(raw, self.file.read_bytes())
        return response

    def scheduled(self, **kwargs):
        due = self.wake()["due_utc"]
        return dict(dict(op="wake", status="scheduled", id="fixture-host", cycle=1,
                         thread_id=ORCHESTRATOR, due_utc=due, scheduled_utc=due), **kwargs)

    def cancel(self):
        return dict(op="wake", status="cancelled", id="fixture-host", thread_id=ORCHESTRATOR)

    def test_compact_updates_and_scoped_read(self):
        self.write(PLAN)
        for n in range(30):
            key = f"component-{n}"
            result = self.write(assign(key), submit(key, evidence="private" * 80), review(key))
            self.assertEqual(result["changed"], {key: "passed"})
            self.assertEqual(result["passed"], n + 1)
            self.assertLess(len(json.dumps(result)), 400)
            self.assertNotIn("private", json.dumps(result))
        self.assertNotIn("tasks", self.run_cli("show", self.project, "--compact"))
        row = self.run_cli("show", self.project, "--task", "component-1")
        self.assertEqual(row["task"]["worker"], "component-1-W")
        self.assertNotIn("component-2-W", json.dumps(row))
        self.run_cli("show", self.project, "--task", "unknown", fail=True)
        self.assertEqual(len(self.run_cli("show", self.project)["tasks"]), 30)
        result = self.write(*[assign("later-" + str(i)) for i in range(20)])
        self.assertEqual((len(result["changed"]), result["more"]), (8, 12))

    def test_short_wait_long_heartbeat_and_retarget(self):
        self.assertEqual(self.wake()["action"], "stop")
        self.write(PLAN, assign("A", 30), assign("B", 600))
        wait = self.wake()
        self.assertEqual(wait["action"], "wait")
        self.assertTrue(0 < wait["timeout_ms"] <= 30000)
        self.assertEqual(self.wake("--leaving")["action"], "arm")
        self.write(submit(), review())
        self.assertEqual(self.wake()["action"], "arm")
        event = self.scheduled()
        for change in (dict(thread_id="other"), dict(cycle=2), dict(id=""),
                       dict(due_utc="2020-01-01T00:00:00Z"), dict(scheduled_utc="unreadable"),
                       dict(scheduled_utc="2030-02-01T00:00:00")):
            self.change(dict(event, **change), fail=True)
        far = datetime.fromisoformat(event["due_utc"]) + timedelta(minutes=5)
        self.change(dict(event, scheduled_utc=far.isoformat()), fail=True)
        self.change(event, self.cancel(), fail=True)
        result = self.write(event)
        self.assertEqual(result["wake"]["action"], "scheduled")
        self.assertIn("timeout_ms", self.wake())
        self.change(dict(event, id="duplicate"), fail=True)
        self.write(dict(op="eta", id="B", attempt=1, eta_s=900))
        self.assertEqual(self.wake()["action"], "replace")
        self.change(event, fail=True)
        self.write(self.scheduled())
        self.assertEqual(self.wake()["action"], "scheduled")
        self.write(dict(op="pause", reason="user paused"))
        self.assertEqual(self.wake()["action"], "cancel")
        self.assertIsNone(self.state["next_wake_utc"])
        self.change(dict(op="resume"), fail=True)
        self.change(dict(self.cancel(), id="wrong"), fail=True)
        self.write(self.cancel())
        self.assertEqual(self.wake()["action"], "stop")
        self.write(dict(op="resume"))
        self.assertEqual(self.wake()["action"], "arm")

    def test_five_minute_request_survives_dispatch_delay(self):
        self.write(PLAN, assign(seconds=300))
        self.assertEqual(self.wake()["action"], "arm")
        # Advance the test clock relative to assignment without sleeping.
        state = json.loads(self.file.read_bytes())
        due = (datetime.fromisoformat(state["tasks"]["A"]["eta"]) - timedelta(seconds=20)).isoformat()
        self.assertEqual(state["wake_requested"], state["tasks"]["A"]["eta"])
        state["tasks"]["A"]["eta"] = state["wake_requested"] = due
        self.file.write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(self.wake()["action"], "arm")
        self.write(dict(op="eta", id="A", attempt=1, eta_s=60))
        self.assertEqual(self.wake()["action"], "wait")
        self.assertNotIn("wake_requested", json.loads(self.file.read_bytes()))

    def test_unavailable_then_expired(self):
        self.write(PLAN, assign(seconds=501))
        event = dict(op="wake", status="unavailable", reason="No host timer",
                     cycle=1, thread_id=ORCHESTRATOR, due_utc=self.wake()["due_utc"])
        self.write(event)
        self.assertEqual(self.wake()["action"], "wait")
        self.assertTrue(self.wake()["fallback"])
        self.write(dict(op="eta", id="A", attempt=1, eta_s=600))
        self.assertEqual(self.wake()["action"], "arm")
        state = json.loads(self.file.read_bytes())
        state["tasks"]["A"]["eta"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        self.file.write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(self.wake()["action"], "check")
        self.assertNotIn("timeout_ms", self.wake())
        self.change(self.scheduled(), fail=True)

    def test_approval_stops_checks_and_requires_timer_cleanup(self):
        self.write(PLAN, assign(), submit(), review(), build(), assign("I", 500, True))
        self.write(self.scheduled())
        result = self.write(integration_submit("I"), review("I", checks=CHECKS), *final_review())
        self.assertEqual(result["phase"], "awaiting_approval")
        self.assertEqual(result["wake"]["action"], "cancel")
        self.assertIsNone(result["next_wake_utc"])
        self.write(self.cancel())
        self.assertEqual(self.write(sign())["wake"]["action"], "stop")
        self.change(self.cancel(), fail=True)

    def test_retry_decision_and_unchanged_rebuild(self):
        self.write(dict(PLAN, max_attempts=1), assign(), submit(), review(), build(),
                   assign("I", 600, True), integration_submit("I"))
        blocked = self.write(review("I", verdict="FAIL", eta_s=10))
        self.assertEqual(blocked["attention"], {"I": "replan"})
        self.assertEqual(blocked["wake"]["action"], "stop")
        self.change(build(), fail=True)
        self.write(build("fixed"))
        self.assertEqual(self.state["revision"], "fixed")


if __name__ == "__main__":
    unittest.main()
