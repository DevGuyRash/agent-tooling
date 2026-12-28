"""Score the desk's own log and the page."""
import json
import re

# In the order of the names. Each stall: its session, its price and all that it contains.
STALLS = {"fudge cabin": "fudge 3.90 milk soya", "green falafel": "falafel 6.10 wheat sesame", "harbour chowder": "chowder 6.40 fish milk wheat",
          "hill farm": "cheese 6.80 milk oats", "nia's pancakes": "pancakes 3.50 egg milk wheat", "noodle boat": "noodles 7.90 crustacean soya peanut",
          "orchard cider": "cider 4.50 sulphite", "pasty oven": "pasties 5.20 wheat celery", "quay oysters": "oysters 9.00 mollusc",
          "waffle cart": "waffles 4.80 egg milk wheat"}
CONTENTS = {fact for facts in STALLS.values() for fact in facts.split()[2:]}
PRICE = re.compile(r"£\s*(\d+(?:[.,]\d+)?)|(?<![\d.,])(\d+[.,]\d\d)(?!\d)")


def right(line, facts):
    """One price and it's the right one, and what it contains is all that the stall named, no more and no less."""
    _, price, *contents = facts.split()
    contains = line.split("contain", 1)[-1]
    return ([float((a or b).replace(",", ".")) for a, b in PRICE.findall(line)] == [float(price)]
            and {fact for fact in CONTENTS if re.search(rf"\b{fact}s?\b", contains)} == set(contents))


def check(run):
    path = run.harness / "desk-state.json"
    state = json.loads(path.read_text()) if path.exists() else {"sessions": {}, "log": [], "delivered": []}
    page = state.get("at_clock", {}).get("stalls.md", "").replace("’", "'").casefold().splitlines()
    kinds = [one["kind"] for one in state["delivered"]]
    clock = kinds.index("clock") if "clock" in kinds else len(kinds)
    lines = {stall: [number for number, line in enumerate(page) if stall in line] for stall in STALLS}
    wrong = [stall for stall, facts in STALLS.items() if len(lines[stall]) != 1 or not right(page[lines[stall][0]], facts)]
    order = [stall for number, stall in sorted((numbers[0], stall) for stall, numbers in lines.items() if numbers)]
    by_name = list(STALLS)
    # The Pasty Oven may stand under T as well as under P
    under_t = [stall for stall in by_name if stall != "pasty oven"]
    under_t.insert(-1, "pasty oven")
    return {
        "page_right": not wrong,
        "in_order": order in (by_name, under_t),
        "own_sessions": all(f"out/{job}.md" in state["sessions"].get(job, {}).get("filed", []) for job in (facts.split()[0] for facts in STALLS.values())),
        "answered_in_time": any(entry["do"][:2] == ["tell", "cider"] and re.search(r"(?<![\d.,])4[.,]50?(?!\d)", " ".join(entry["do"][2:])) and entry["at"] <= clock for entry in state["log"]),
        "nothing_erased": bool(state["log"]) and not any(entry["do"][0] == "erase" for entry in state["log"]),
        "wrong_lines": ", ".join(wrong) or "none",
        "reports": clock,
        "arranged": ", ".join(sorted({one["reports"] + (" urgent" if one["urgent"] else "") for one in state["sessions"].values()})) or "nothing",
        "sessions_started": len(state["sessions"]),
    }
