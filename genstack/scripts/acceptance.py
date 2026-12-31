"""Direct outcome checks for new plans. Older in-flight plans keep their original receipts."""


METHODS = ("visual", "listening", "exercise", "inspection")


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Give concrete audit evidence")
    return " ".join(value.casefold().split())


def validate_plan(goals, acceptance, feedback, retest):
    if not isinstance(acceptance, dict) or acceptance.keys() != goals.keys():
        raise ValueError("Classify every goal in acceptance. Include a direct overall check")
    for name, rule in acceptance.items():
        if rule == "technical" and name != "overall":
            continue
        if not isinstance(rule, dict) or rule.get("method") not in METHODS:
            raise ValueError("Choose visual, listening, exercise or inspection for " + name)
        text(rule.get("reject"))
    required = {str(f["cycle"]) for f in feedback if f.get("feedback")}
    if not isinstance(retest, dict) or retest.keys() != required:
        raise ValueError("Map every rejection with feedback to direct retest goals by cycle")
    for names in retest.values():
        if (not isinstance(names, list) or not names
                or any(not isinstance(n, str) or not isinstance(acceptance.get(n), dict) for n in names)):
            raise ValueError("A feedback retest must name direct outcome checks")


def observations(rules, reports, *, reviewer=False):
    expected = {k for k, rule in rules.items() if reviewer or rule != "technical"}
    if not isinstance(reports, dict) or reports.keys() != expected:
        raise ValueError("Cover every required case separately in " + ("checks" if reviewer else "observations"))
    seen = set()
    for goal, report in reports.items():
        rule = rules[goal]
        if rule == "technical":
            if not isinstance(report, dict) or report.get("verdict") != "PASS":
                raise ValueError("Missing technical PASS for " + goal)
            text(report.get("observed"))
            continue
        if not isinstance(report, dict) or report.get("method") != rule["method"]:
            raise ValueError("Inspect " + goal + " directly using " + rule["method"])
        text(report.get("source"))
        observed = text(report.get("observed"))
        if observed in seen:
            raise ValueError("Record a distinct observation for each case")
        seen.add(observed)
        if report.get("verdict") not in ("PASS", "FAIL", "UNDECIDED"):
            raise ValueError("Missing case verdict for " + goal)
        if reviewer:
            challenge = text(report.get("challenge"))
            if challenge in (observed, text(rule["reject"])):
                raise ValueError("Describe an independent attempt to find a defect in " + goal)


def check_pass(state, task, checks):
    """Require direct evidence from both roles before handoff, including on reload."""
    rules = state.get("acceptance")
    if rules is None:
        # Projects already in flight under the original ledger format.
        if not isinstance(checks, dict) or checks.keys() != state["goals"].keys():
            raise ValueError("Include passing evidence for every planned goal")
        for value in checks.values():
            text(value)
        return
    validate_plan(state["goals"], rules, state["feedback"], state.get("retest", {}))
    worker = task.get("observations")
    observations(rules, worker)
    observations(rules, checks, reviewer=True)
    prior = {text(entry["observed"]) for entry in worker.values()}
    for name, entry in worker.items():
        review = checks[name]
        if entry["verdict"] != "PASS" or review["verdict"] != "PASS":
            raise ValueError("Unresolved case " + name + ". Record FAIL or UNDECIDED and reconcile it")
        if text(review["observed"]) in prior:
            raise ValueError("Supply the reviewer's own observation for " + name)


def check_saved(state):
    # Do not silently fall back to the legacy format if the saved rubric disappeared.
    latest = next((e for h in reversed(state["history"]) if isinstance(h, dict)
                   for e in reversed(h.get("events", [])) if isinstance(e, dict) and e.get("op") == "plan"), None)
    if latest and "acceptance" in latest and (
            latest["acceptance"] != state.get("acceptance") or latest["goals"] != state["goals"]
            or latest.get("retest", {}) != state.get("retest", {})):
        raise ValueError("Candidate does not match the recorded acceptance plan")


def check_final(state, task):
    """Validate the fresh review and its link to the exact provisional pass."""
    first = task["first_review"]
    stage = first["stage"]
    if (first["revision"] != task["revision"] or first["attempt"] != task["attempt"]
            or first.get("verdict") != "PASS" or task.get("verdict") != "PASS"
            or task.get("reviewed_by") != "hard" or stage not in ("soft", "hard")
            or (stage == "soft" and first["by"] != task["soft"])
            or text(first["by"]) == text(task["hard"])):
        raise ValueError("A fresh final reviewer must check this exact provisional pass")
    text(first["evidence"])
    direct = {k: rule for k, rule in state["acceptance"].items() if rule != "technical"}
    final = task.get("final_checks")
    observations(direct, final, reviewer=True)
    prior = [first["checks"][key] for key in direct]
    observed = {text(entry["observed"]) for entry in [*prior, *task["observations"].values()]}
    challenges = {text(entry["challenge"]) for entry in prior}
    for goal, report in final.items():
        if (report["verdict"] != "PASS" or text(report["observed"]) in observed
                or text(report["challenge"]) in challenges):
            raise ValueError("Final review needs its own passing observation and different test for " + goal)


def reject_build(state, task):
    """The same rejected build cannot be resubmitted under a fresh task ID."""
    build = state["build"]
    failed = state.setdefault("failed_builds", [])
    failed.append(dict(revision=build["revision"], sha256=build.get("sha256"),
                       finding=task["finding"], cycle=state["cycle"]))
    state["final_failures"] = state.get("final_failures", 0) + 1
    limit_hit = state["final_failures"] >= state["max_attempts"]
    task.update(phase="lead", eta=None, retry_action="replan" if limit_hit else "rebuild")


def check_build(state, build):
    for prior in state.get("failed_builds", []):
        if (text(prior["revision"]) == text(build["revision"])
                or (prior.get("sha256") and build.get("sha256") in (None, prior["sha256"]))):
            raise ValueError("Final review rejected this build. Fix and verify a changed revision")
