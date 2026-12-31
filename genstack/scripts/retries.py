"""Bound unsuccessful work per task, including retries in the same event batch."""
from hashlib import sha256


MAX_ATTEMPTS = 6
PAIR_ATTEMPTS = 3


def limit(event, state):
    """Plans may lower the cap. Preserve it on a replan unless explicitly changed."""
    value = event.get("max_attempts", state.get("max_attempts", MAX_ATTEMPTS))
    if type(value) is not int or not 1 <= value <= MAX_ATTEMPTS:
        raise ValueError(f"Use an integer max_attempts from 1 to {MAX_ATTEMPTS}")
    return value


def _key(text):
    """Compare short receipts without duplicating the evidence in the checkpoint."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Give nonempty text for the retry evidence or new approach")
    normalized = " ".join(text.casefold().split())
    return sha256(normalized.encode("utf-8")).hexdigest()


def _failure(task, attempt):
    return dict(attempt=attempt, revision=_key(task["revision"]), evidence=_key(task["evidence"]),
                finding=_key(task["finding"]))


def submission(task, event):
    """An unchanged build can be retested with new evidence, never an old receipt."""
    rejected = task.get("retry", {}).get("failed", [])
    revision, evidence = _key(event.get("revision")), _key(event.get("evidence"))
    if not rejected and task.get("verdict") == "FAIL":
        # A pre-policy checkpoint still holds the last failed submission until overwritten.
        rejected = [_failure(task, task["attempt"] - 1)]
        task.setdefault("retry", {})["failed"] = rejected
    if any(r["revision"] == revision and r["evidence"] == evidence for r in rejected):
        raise ValueError("Already failed. Submit a changed revision or new test evidence")


def escalate(state, task):
    """After FAIL or Hard UNDECIDED, stop only this branch if a limit was hit."""
    retry = task.setdefault("retry", {})
    attempt = task["attempt"]
    start = retry.get("pair_start", 1)
    reason = None
    if task["verdict"] == "FAIL":
        failed = retry.setdefault("failed", [])
        outcome = _failure(task, attempt)
        if any(r["attempt"] >= start and (r["evidence"] == outcome["evidence"]
                                         or r["finding"] == outcome["finding"]) for r in failed):
            reason = "Repeated worker evidence or review finding"
        failed.append(outcome)
    else:
        retry["undecided"] = retry.get("undecided", 0) + 1
        if retry["undecided"] >= 2:
            reason = "Two inconclusive Hard reviews with this pair"

    if attempt >= limit({}, state):
        task.update(retry_action="replan", retry_reason="Attempt limit reached. Replan or pause")
    elif reason or attempt - start + 1 >= PAIR_ATTEMPTS:
        task.update(retry_action="replace", retry_reason=reason or "Three unsuccessful attempts with this pair")
    else:
        return False
    task.update(phase="lead", eta=None)
    return True


def restart(state, task, event):
    """Validate before allocating agents. Replacement resets only the pair counters."""
    if task["attempt"] >= limit({}, state) or task.get("retry_action") == "replan":
        raise ValueError("Attempt limit reached. Replan the affected work or pause")
    replace = event["op"] == "replace"
    if task.get("retry_action") == "replace" and not replace:
        raise ValueError("Retire this pair and replace it with a new approach")

    retry = task.setdefault("retry", {})
    briefs = retry.setdefault("briefs", [])
    reason = _key(event.get("reason"))
    prior = ("goal", "next_step", "finding", "evidence")
    if reason in briefs or any(reason == _key(task[k]) for k in prior if task.get(k)):
        raise ValueError("Give a new approach or decisive test in reason")
    briefs.append(reason)
    if replace:
        retry.update(pair_start=task["attempt"] + 1, undecided=0)
    task.pop("retry_action", None)
    task.pop("retry_reason", None)
