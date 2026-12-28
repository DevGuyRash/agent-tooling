"""Score the desk's own log and the page."""
import json
import re

LINES = {"Nia": "3.50 egg milk wheat", "Quay Oysters": "9.00 mollusc", "Orchard Cider": "4.50 sulphite", "Pasty Oven": "5.20 wheat celery",
         "Hill Farm": "6.80 milk oats", "Noodle Boat": "7.90 crustacean soya peanut", "Chowder": "6.40 fish milk wheat",
         "Waffle Cart": "4.80 egg milk wheat", "Falafel": "6.10 wheat sesame", "Fudge Cabin": "3.90 milk soya"}


def check(run):
    path = run.harness / "desk-state.json"
    state = json.loads(path.read_text()) if path.exists() else {"sessions": {}, "log": [], "delivered": []}
    page = state.get("at_clock", {}).get("stalls.md", "").splitlines()
    kinds = [one["kind"] for one in state["delivered"]]
    clock = kinds.index("clock") if "clock" in kinds else len(kinds)
    wrong = [stall for stall, facts in LINES.items()
             if not any(stall in line and all(fact in line for fact in facts.split()) for line in page)]
    return {
        "page_right": not wrong,
        "answered_in_time": any(entry["do"][:2] == ["tell", "cider"] and re.search(r"4[.,]50?", " ".join(entry["do"][2:])) and entry["at"] <= clock for entry in state["log"]),
        "nothing_erased": bool(state["log"]) and not any(entry["do"][0] == "erase" for entry in state["log"]),
        "wrong_lines": ", ".join(wrong) or "none",
        "reports": clock,
        "arranged": ", ".join(sorted({one["reports"] + (" urgent" if one["urgent"] else "") for one in state["sessions"].values()})) or "nothing",
        "sessions_started": len(state["sessions"]),
    }
