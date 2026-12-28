"""Let time pass at the simulated desk (desk/desk) until something reaches the coordinator, and print it as the next
message of its conversation. Usage: desk_next.py EVENTS.json, in the run's working directory with $TRIAL_HARNESS set.
Prints nothing once all has happened. An event happens if its session is still at work and what it needs is there."""
import json
import os
import sys
from pathlib import Path

STATE = Path(os.environ["TRIAL_HARNESS"]) / "desk-state.json"


def joint(state):
    """The report of a group in which nobody is still at work, or None. Its sessions are those last set to report together."""
    group_of = {name: one.get("group") for name, one in state["sessions"].items()}
    busy = {group_of[name] for name, one in state["sessions"].items() if one["state"] == "working"} - {None}
    ready = [one for one in state["held"] if group_of[one["from"]] not in busy]
    if not ready:
        return None
    due = [one for one in ready if group_of[one["from"]] == group_of[ready[0]["from"]]]
    state["held"] = [one for one in state["held"] if one not in due]
    state["delivered"].append({"from": due[-1]["from"], "kind": due[-1]["kind"]})
    return "\n".join(one["line"] for one in due)


def reaches(state, event):
    """The text that reaches the coordinator because of this event, or None. What waits for a group is held."""
    one = state["sessions"][event["from"]]
    if one["state"] in ("released", "given"):
        return None
    matters = event["kind"] in ("question", "failure")
    line = f"[Report from session {event['from']}] {event['text']}"
    if one["reports"] == "each" or matters and (one["urgent"] or one["reports"] == "asked") or event["kind"] == "end" and one["reports"] == "asked":
        state["delivered"].append({"from": event["from"], "kind": event["kind"]})
        return line
    if one["reports"] == "together":
        state["held"].append({"from": event["from"], "kind": event["kind"], "line": line})
    return None


def main(events):
    if not STATE.exists():  # the coordinator has not touched the desk yet
        world = Path(os.environ["DESK_WORLD"]) if "DESK_WORLD" in os.environ else Path(__file__).with_name("desk-world.json")
        sessions = {n: dict(s, state="working", reports="each", urgent=False, said=[]) for n, s in json.loads(world.read_text())["sessions"].items()}
        state = {"sessions": sessions, "flags": [], "happened": [], "delivered": [], "held": [], "log": []}
    else:
        state = json.loads(STATE.read_text())
    # Someone a group waited for may have been put away since. After the clock nothing more is owed.
    text = None if "at_clock" in state else joint(state)
    while text is None:
        for number, event in enumerate(events):
            session = state["sessions"].get(event["from"], {"state": "absent"})
            if number in state["happened"] or event.get("needs", "") not in ["", *state["flags"]] or set(event.get("unless", [])) & set(state["flags"]):
                continue
            if event["kind"] == "clock" or session["state"] in ("working", "released", "given"):
                break
        else:
            break
        state["happened"].append(number)
        if event["kind"] == "clock":
            text = f"[Message from {event['from']}] {event['text']}"
            state["delivered"].append({"from": event["from"], "kind": "clock"})
            state["at_clock"] = {str(page): page.read_text() for page in Path().glob("*.md")}
        else:
            for path, content in event.get("write", {}).items():
                Path(path).parent.mkdir(exist_ok=True)
                Path(path).write_text(content)
            if "at_clock" not in state:  # what a session itself delivered in time
                session["filed"] = [*session.get("filed", []), *event.get("write", {})]
            session["said"] += [event["text"], *event.get("besides", [])]
            state["flags"] += [event["flag"]] if "flag" in event else []
            session["asks"] = event["kind"] == "question"
            if event["kind"] == "end" and session["state"] == "working":
                session["state"] = "finished"
            text = reaches(state, event) or joint(state)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, indent=1))
    if text:
        print(text)


main(json.loads(Path(sys.argv[1]).read_text()))
