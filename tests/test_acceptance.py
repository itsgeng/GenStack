"""Exercise direct acceptance with synthetic carton artwork and review receipts."""
import hashlib
import json
import unittest

if __package__:
    from .test_ledger import LedgerFixture, assign, build, review, sign, submit
else:
    from test_ledger import LedgerFixture, assign, build, review, sign, submit


RULES = dict(overall=dict(method="visual", reject="Flavor name disappears at shelf size"),
             fold=dict(method="visual", reject="A letter crosses the carton crease"),
             pixels="technical")
CARTON = dict(op="plan", roadmap="Lay out and proof the carton", acceptance=RULES,
              goals=dict(overall="Recognizable tea flavor", fold="Keep text clear of folds",
                         pixels="Export a 1200 by 800 image"))
WORKER = dict(
    overall=dict(source="front.png at 25%", method="visual", verdict="PASS",
                 observed="Mint is legible above the cup"),
    fold=dict(source="folded proof, right panel", method="visual", verdict="PASS",
              observed="The last letter ends before the crease"))
REVIEWER = dict(
    overall=dict(source="shelf mockup", method="visual", verdict="PASS",
                 challenge="Covered the leaf illustration to remove the flavor cue",
                 observed="I could identify the mint box by its heading alone"),
    fold=dict(source="crease overlay", method="visual", verdict="PASS",
              challenge="Shifted the fold line inward by the trim tolerance",
              observed="A strip of white still separates the text from the fold"),
    pixels=dict(verdict="PASS", observed="PNG header reports 1200 by 800"))
FINAL = dict(
    overall=dict(source="grayscale shelf image", method="visual", verdict="PASS",
                 challenge="Removed color and placed three flavors together",
                 observed="Mint is readable on the middle carton without color cues"),
    fold=dict(source="angled photo of the folded box", method="visual", verdict="PASS",
              challenge="Viewed the print at a shallow angle along the seam",
              observed="The entire word stays visible on the flat side panel"))


def assemble(suffix="", version="v1"):
    part = "A" + suffix
    return (assign(part), submit(part, version=version), review(part, version=version),
            build(version), assign("I" + suffix, integrate=True))


def challenge(task="I", version="v1"):
    return dict(op="challenge", id=task, by=task + "-F", attempt=1,
                revision=version, effort="high", eta_s=60)


def final_pass(task="I", version="v1", checks=FINAL):
    return review(task, version=version, by=task + "-F", checks=checks,
                  evidence="Fresh review of the direct cases")


class Acceptance(LedgerFixture):
    def setUp(self):
        super().setUp()
        self.state = self.run_cli("bind", self.project, 0)

    def first_pass(self):
        self.change(CARTON, *assemble(), submit("I", observations=WORKER),
                    review("I", checks=REVIEWER))

    def present(self):
        self.first_pass()
        self.change(challenge(), final_pass())
        self.assertEqual(self.state["phase"], "awaiting_approval")

    def test_plan_classifies_every_goal_and_requires_a_direct_overall_test(self):
        missing = CARTON.copy()
        del missing["acceptance"]
        self.change(missing, fail=True)
        for rules in (dict(overall=RULES["overall"], fold=RULES["fold"]),
                      dict(RULES, extra="technical"), dict(RULES, overall="technical"),
                      dict(RULES, fold="visual"), dict(RULES, fold=dict(method="visual")),
                      dict(RULES, fold=dict(RULES["fold"], reject=" ")),
                      dict(RULES, fold=dict(RULES["fold"], method="metrics"))):
            with self.subTest(rules=rules):
                self.change(dict(CARTON, acceptance=rules), fail=True)
        self.assertEqual(self.change(CARTON)["acceptance"], RULES)

    def test_interactive_preview_can_mix_direct_methods(self):
        goals = dict(overall="Explore the carton by keyboard", voice="Hear the flavor",
                     copy="Find the ingredients in the transcript")
        rules = dict(overall=dict(method="exercise", reject="Rotation requires a mouse"),
                     voice=dict(method="listening", reject="The spoken flavor is cut off"),
                     copy=dict(method="inspection", reject="Transcript drops an ingredient"))
        worker = dict(
            overall=dict(method="exercise", source="preview", verdict="PASS",
                         observed="Right arrow shows the next panel"),
            voice=dict(method="listening", source="intro", verdict="PASS",
                       observed="The whole word mint is audible"),
            copy=dict(method="inspection", source="transcript", verdict="PASS",
                      observed="Tea and mint appear in the list"))
        checks = dict(
            overall=dict(method="exercise", source="preview", verdict="PASS",
                         challenge="Rotated past the last panel", observed="Focus returned to the front"),
            voice=dict(method="listening", source="intro", verdict="PASS",
                       challenge="Replayed the ending", observed="The final consonant survives the fade"),
            copy=dict(method="inspection", source="transcript", verdict="PASS",
                      challenge="Compared with the carton", observed="Both printed ingredients match"))
        final = dict(
            overall=dict(method="exercise", source="preview", verdict="PASS",
                         challenge="Navigated backwards", observed="Left arrow opened the back panel"),
            voice=dict(method="listening", source="intro", verdict="PASS",
                       challenge="Listened in mono", observed="Mint remained clear over the music"),
            copy=dict(method="inspection", source="transcript", verdict="PASS",
                      challenge="Read the plain text export", observed="Mint follows tea in the export"))
        self.change(dict(CARTON, goals=goals, acceptance=rules), *assemble(),
                    submit("I", observations=worker), review("I", checks=checks),
                    challenge(), final_pass(checks=final))
        self.assertEqual(self.change(sign())["phase"], "approved")

    def test_worker_must_observe_every_direct_case_separately(self):
        self.change(CARTON, *assemble())
        missing = submit("I", observations=WORKER)
        del missing["observations"]
        self.change(missing, fail=True)
        self.change(submit("I", observations={"overall": WORKER["overall"]}), fail=True)
        for fields in (dict(method="inspection"), dict(source=" "), dict(observed=""),
                       dict(verdict="OK"), dict(observed=WORKER["overall"]["observed"].upper())):
            with self.subTest(fields=fields):
                reports = dict(WORKER, fold=dict(WORKER["fold"], **fields))
                self.change(submit("I", observations=reports), fail=True)
        state = self.change(submit("I", observations=WORKER))
        self.assertEqual(state["tasks"]["I"]["observations"], WORKER)

    def test_soft_pass_needs_independent_challenges_and_passing_checks(self):
        self.change(CARTON, *assemble(), submit("I", observations=WORKER))
        missing = REVIEWER["fold"].copy()
        del missing["challenge"]
        for checks in (dict(overall=REVIEWER["overall"], pixels=REVIEWER["pixels"]),
                       dict(REVIEWER, pixels="PNG header reports 1200 by 800"),
                       dict(REVIEWER, pixels=dict(verdict="FAIL", observed="Header reads 600 by 400")),
                       dict(REVIEWER, pixels=dict(verdict="PASS", observed=" ")),
                       dict(REVIEWER, fold="looks good"), dict(REVIEWER, fold=missing)):
            with self.subTest(checks=checks):
                self.change(review("I", checks=checks), fail=True)
        for fields in (dict(method="inspection"), dict(source=""), dict(challenge=" "),
                       dict(challenge=RULES["fold"]["reject"]), dict(verdict="FAIL"),
                       dict(verdict="UNDECIDED"), dict(observed=REVIEWER["overall"]["observed"]),
                       dict(observed="  " + WORKER["fold"]["observed"].upper())):
            with self.subTest(fields=fields):
                checks = dict(REVIEWER, fold=dict(REVIEWER["fold"], **fields))
                self.change(review("I", checks=checks), fail=True)
        state = self.change(review("I", checks=REVIEWER))
        self.assertEqual(state["phase"], "working")
        self.assertNotIn("checks", state)
        task = state["tasks"]["I"]
        self.assertEqual((task["phase"], task["retry_action"]), ("lead", "challenge"))
        first = task["first_review"]
        self.assertEqual((first["by"], first["stage"], first["checks"]), ("I-S", "soft", REVIEWER))

    def test_neither_reviewer_can_override_an_unresolved_worker_case(self):
        failed = dict(WORKER, fold=dict(WORKER["fold"], verdict="FAIL",
                                       observed="The crease clips the final letter"))
        unsure = dict(WORKER, fold=dict(WORKER["fold"], verdict="UNDECIDED",
                                       observed="Glare obscures the edge of the label"))
        self.change(CARTON, *assemble(), submit("I", observations=failed))
        self.change(review("I", checks=REVIEWER), fail=True)
        self.change(review("I", verdict="FAIL", eta_s=15),
                    submit("I", attempt=2, evidence="Second proof under glass", observations=unsure),
                    review("I", attempt=2, verdict="UNDECIDED", hard="H", eta_s=15))
        self.change(review("I", attempt=2, by="H", checks=REVIEWER), fail=True)
        self.assertEqual(self.state["tasks"]["I"]["phase"], "hard")

    def test_hard_pass_also_requires_an_independent_test(self):
        self.change(CARTON, *assemble(), submit("I", observations=WORKER),
                    review("I", verdict="UNDECIDED", hard="H", eta_s=15))
        self.change(review("I", by="H", checks=dict(WORKER, pixels=REVIEWER["pixels"])), fail=True)
        bad = dict(REVIEWER, fold=dict(REVIEWER["fold"], verdict="UNDECIDED"))
        self.change(review("I", by="H", checks=bad), fail=True)
        state = self.change(review("I", by="H", checks=REVIEWER))
        first = state["tasks"]["I"]["first_review"]
        self.assertEqual((first["stage"], first["by"]), ("hard", "H"))
        self.assertEqual(state["tasks"]["I"]["retry_action"], "challenge")
        self.change(sign(), fail=True)
        self.change(dict(challenge(), by="H"), fail=True)
        self.change(challenge(), final_pass())
        self.assertEqual(self.run_cli("show", self.project)["phase"], "awaiting_approval")

    def test_challenge_cannot_be_skipped_or_reassigned_to_a_previous_participant(self):
        self.first_pass()
        self.change(sign(), fail=True)
        self.change(final_pass(), fail=True)
        for fields in (dict(by="I-S"), dict(by="I-W"), dict(by="A-S"), dict(revision="old"),
                       dict(attempt=2), dict(effort="low")):
            with self.subTest(fields=fields):
                self.change(dict(challenge(), **fields), fail=True)
        task = self.change(challenge())["tasks"]["I"]
        self.assertEqual((task["phase"], task["hard"]), ("hard", "I-F"))
        self.change(sign(), fail=True)
        self.change(dict(final_pass(), by="I-S"), fail=True)
        self.change(dict(challenge(), by="other"), fail=True)
        state = self.change(final_pass())
        self.assertEqual(state["phase"], "awaiting_approval")
        self.assertEqual(state["checks"], REVIEWER)
        self.assertEqual(state["tasks"]["I"]["final_checks"], FINAL)
        self.assertEqual(self.change(sign())["phase"], "approved")

    def test_final_review_needs_a_new_challenge_and_observation_for_each_direct_case(self):
        self.first_pass()
        self.change(challenge())
        self.change(final_pass(checks=dict(overall=FINAL["overall"])), fail=True)
        self.change(final_pass(checks=dict(FINAL, pixels=REVIEWER["pixels"])), fail=True)
        swapped = dict(overall=REVIEWER["fold"], fold=REVIEWER["overall"])
        self.change(final_pass(checks=swapped), fail=True)
        self.change(final_pass(checks=dict(FINAL, fold=dict(FINAL["fold"],
                    challenge=REVIEWER["overall"]["challenge"]))), fail=True)
        for fields in (dict(observed=WORKER["fold"]["observed"]),
                       dict(observed=REVIEWER["fold"]["observed"]),
                       dict(challenge=REVIEWER["fold"]["challenge"]),
                       dict(observed=FINAL["overall"]["observed"]),
                       dict(challenge=" "), dict(method="inspection"), dict(verdict="FAIL")):
            with self.subTest(fields=fields):
                checks = dict(FINAL, fold=dict(FINAL["fold"], **fields))
                self.change(final_pass(checks=checks), fail=True)
        self.assertEqual(self.change(final_pass())["phase"], "awaiting_approval")

    def test_final_failure_requires_changed_build_and_both_reviews_again(self):
        self.first_pass()
        self.change(challenge(), review("I", by="I-F", verdict="FAIL",
                                       evidence="Seam hides the last letter when viewed from the side"))
        task = self.state["tasks"]["I"]
        self.assertEqual((task["phase"], task["retry_action"]), ("lead", "rebuild"))
        self.change(sign(), fail=True)
        self.change(build(), fail=True)
        self.change(dict(challenge(), by="other"), fail=True)
        retry = dict(op="continue", id="I", attempt=1, reason="View from above", eta_s=10)
        self.change(retry, fail=True)
        self.change(dict(retry, op="replace", worker="other-W", soft="other-S"), fail=True)
        self.change(build("v2"), assign("I2", integrate=True),
                    submit("I2", version="v2", observations=WORKER))
        self.change(challenge("I2", "v2"), fail=True)
        self.change(review("I2", version="v2", checks=REVIEWER))
        self.change(sign(version="v2"), fail=True)
        self.change(challenge("I2", "v2"), final_pass("I2", "v2"))
        self.assertEqual(self.change(sign(version="v2"))["phase"], "approved")

    def test_changed_artifact_cannot_be_presented_as_the_reviewed_build(self):
        path = self.project / "proof.txt"
        path.write_bytes(b"original")
        events = list(assemble())
        events[3].update(file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        self.change(CARTON, *events, submit("I", observations=WORKER), review("I", checks=REVIEWER))
        path.write_bytes(b"unreviewed")
        self.change(challenge(), fail=True)
        path.write_bytes(b"original")
        self.change(challenge())
        path.write_bytes(b"unreviewed")
        self.change(final_pass(), fail=True)
        self.assertEqual(self.state["phase"], "working")

    def test_final_failures_force_a_replan_and_keep_rejected_artifacts_blocked(self):
        path = self.project / "proof.txt"
        path.write_bytes(b"defective")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        events = list(assemble())
        events[3].update(file=path.name, sha256=digest)
        self.change(dict(CARTON, max_attempts=1), *events, submit("I", observations=WORKER),
                    review("I", checks=REVIEWER), challenge(), review("I", by="I-F", verdict="FAIL"))
        self.assertEqual(self.state["tasks"]["I"]["retry_action"], "replan")
        self.change(build("v2"), fail=True)
        self.change(dict(op="replan", reason="Increase print margins"), CARTON, assign("B"),
                    submit("B"), review("B"))
        self.change(build("v2"), fail=True)
        self.change(build("v2", file=path.name, sha256=digest), fail=True)
        path.write_bytes(b"fixed")
        self.change(build("v2", file=path.name, sha256=hashlib.sha256(path.read_bytes()).hexdigest()))

    def test_undecided_final_reviewer_returns_control_to_the_orchestrator(self):
        self.first_pass()
        self.change(challenge(), review("I", by="I-F", verdict="UNDECIDED",
                                       evidence="The side photo is out of focus"))
        self.assertEqual(self.state["tasks"]["I"]["phase"], "lead")
        self.change(sign(), fail=True)
        self.change(dict(op="continue", id="I", attempt=1, reason="Take a new side photo", eta_s=10))
        self.assertEqual(self.state["tasks"]["I"]["phase"], "worker")

    def test_tampered_candidate_cannot_be_shown_or_approved(self):
        self.present()
        original = self.file.read_bytes()
        for change in ("worker", "reviewer", "technical", "final", "rule", "downgrade"):
            with self.subTest(change=change):
                state = json.loads(original)
                if change == "worker":
                    state["tasks"]["I"]["observations"]["fold"]["verdict"] = "FAIL"
                elif change == "reviewer":
                    del state["checks"]["overall"]["challenge"]
                elif change == "technical":
                    state["checks"]["pixels"]["verdict"] = "UNDECIDED"
                elif change == "final":
                    del state["tasks"]["I"]["final_checks"]["fold"]
                elif change == "rule":
                    state["acceptance"]["fold"]["reject"] = "Ignore the crease"
                else:
                    del state["acceptance"]
                    del state["tasks"]["I"]["observations"]
                    state["checks"] = {goal: "checked" for goal in state["goals"]}
                self.file.write_bytes(json.dumps(state).encode())
                self.run_cli("show", self.project, fail=True)
                self.change(sign(), fail=True)
        self.file.write_bytes(original)
        self.assertEqual(self.change(sign())["phase"], "approved")

    def test_rejected_case_requires_direct_retest_even_after_replanning(self):
        self.present()
        self.change(sign("reject", feedback="Leave more space before the right crease"))
        self.change(CARTON, fail=True)
        for retest in ({"2": ["fold"]}, {"1": []}, {"1": "fold"},
                       {"1": ["pixels"]}, {"1": ["unknown"]}):
            with self.subTest(retest=retest):
                self.change(dict(CARTON, retest=retest), fail=True)
        revised = dict(CARTON, retest={"1": ["fold"]})
        self.change(revised)
        self.change(dict(op="replan", reason="Adjust the trim allowance"))
        self.change(CARTON, fail=True)
        self.change(revised, *assemble("2", "v2"), submit("I2", version="v2", observations=WORKER),
                    review("I2", version="v2", checks=REVIEWER),
                    challenge("I2", "v2"), final_pass("I2", "v2"))
        self.change(sign("reject", cycle=2, version="v2", feedback="Make the flavor larger"))
        self.change(dict(CARTON, retest={"2": ["overall"]}), fail=True)
        both = {"1": ["fold"], "2": ["overall"]}
        self.assertEqual(self.change(dict(CARTON, retest=both))["retest"], both)


if __name__ == "__main__":
    unittest.main()
