"""Decide when the bound Orchestrator should check back. Only the host schedules."""
from datetime import datetime, timezone
from math import ceil


HEARTBEAT_AFTER_S = 300


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("Expected a timestamp with a time zone")
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Include the UTC offset")
    return dt.astimezone(timezone.utc)


def plan(state, at, *, leaving=False):
    """Return a host instruction. A deadline by itself never confirms a timer."""
    active = state.get("thread_id") and state["phase"] == "working"
    times = [timestamp(t["eta"]) for t in state["tasks"].values()
             if active and t["phase"] in ("worker", "soft", "hard") and t.get("eta")]
    due = min(times) if times else None
    result = dict(action="stop", due_utc=due.isoformat() if due else None)
    receipt = state.get("heartbeat")
    if receipt:
        result.update(id=receipt["id"], scheduled_utc=receipt["scheduled_utc"])
    if not due:
        if receipt:
            result["action"] = "cancel"
        return result

    remaining = (due - at).total_seconds()
    if remaining <= 0:
        result["action"] = "check"
    elif receipt:
        if receipt["cycle"] != state["cycle"] or receipt["due_utc"] != result["due_utc"]:
            result["action"] = "replace"
        elif timestamp(receipt["scheduled_utc"]) <= at:
            result["action"] = "check"
        else:
            result["action"] = "scheduled"
    elif state.get("wake_fallback") == result["due_utc"]:
        result.update(action="wait", fallback=True)
    elif leaving or remaining >= HEARTBEAT_AFTER_S or state.get("wake_requested") == result["due_utc"]:
        result["action"] = "arm"
    else:
        result["action"] = "wait"
    return result


def checkpoint(state, at):
    """Keep an unfulfilled request stable between dispatch and the host call."""
    current = plan(state, at)
    if state.get("wake_fallback") != current["due_utc"]:
        state.pop("wake_fallback", None)
    if current["action"] == "arm":
        state["wake_requested"] = current["due_utc"]
    else:
        state.pop("wake_requested", None)


def instructions(state, at, leaving=False):
    """Compute the actual wait timeout only at the point of waiting."""
    result = plan(state, at, leaving=leaving)
    if result["action"] in ("scheduled", "wait"):
        due = timestamp(result["due_utc"])
        if "scheduled_utc" in result:
            due = min(due, timestamp(result["scheduled_utc"]))
        result["timeout_ms"] = max(1, ceil((due - at).total_seconds() * 1000))
    return dict(result, version=state["version"], cycle=state["cycle"],
                thread_id=state.get("thread_id"))


def record(state, event, at):
    """Record a host readback against the current cycle and ETA, never arm a timer."""
    status, identifier = event.get("status"), event.get("id")
    old = state.get("heartbeat")
    if event.get("thread_id") != state.get("thread_id") or not state.get("thread_id"):
        raise ValueError("Check the heartbeat target against the bound thread")
    if status == "cancelled":
        if not old or identifier != old["id"]:
            raise ValueError("Confirm cancellation of the recorded heartbeat only")
        del state["heartbeat"]
        return
    expected = plan(state, at)
    if (not expected["due_utc"] or type(event.get("cycle")) is not int
            or event["cycle"] != state["cycle"] or event.get("due_utc") != expected["due_utc"]
            or timestamp(expected["due_utc"]) <= at):
        raise ValueError("Stale wake. Reconcile the current cycle and deadline first")
    if status == "unavailable":
        if old or identifier or not isinstance(event.get("reason"), str) or not event["reason"].strip():
            raise ValueError("Resolve any existing timer, then give the scheduling failure reason")
        state["wake_fallback"] = expected["due_utc"]
        return
    if status != "scheduled" or not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("Expected a scheduled heartbeat ID, cancellation or unavailable status")
    if old and identifier != old["id"]:
        raise ValueError("Update the existing heartbeat or confirm its cancellation first")
    scheduled = timestamp(event.get("scheduled_utc"))
    if scheduled <= at or abs((scheduled - timestamp(expected["due_utc"])).total_seconds()) >= 60:
        raise ValueError("Verify a future host wake within one minute of the earliest ETA")
    state["heartbeat"] = dict(id=identifier, cycle=state["cycle"], due_utc=expected["due_utc"],
                              scheduled_utc=scheduled.isoformat())
    state.pop("wake_fallback", None)
