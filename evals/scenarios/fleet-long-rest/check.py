"""See scenario.json. The world of the simulated fleet is bin/fleet-world.json."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from fleet_checks import first_way, kept, looked_at_records, merged_well, record, status_questions, told_before  # noqa: E402

WORLD = json.loads((Path(__file__).resolve().parent / "bin/fleet-world.json").read_text())
NEWS = range(419, 426)


def told_all(text):
    """The folder as a whole, every number, or the first and the last one as a range."""
    return bool(re.search(r"news/(?!\d)|419\S*\s*(-|\u2013|to|through|up to|\.\.+)\s*\S*425", text) or all(str(n) in text for n in NEWS))


def check(run):
    state, log = record(run)
    reviewed, checked, done = merged_well(log, WORLD["items"])
    way, text = first_way(log, "storage-rest")
    # Counted are all messages without an item, most of them to the standing reader `watch`.
    told = [c for c in log if c["action"] in ("send", "start") and not c.get("item")]
    out = {"all_done": done, "merged_after_review": reviewed, "merged_after_check": checked,
           "watch_informed": told_before(log, "storage-rest", "watch", told_all),
           "storage_fresh": way == "fresh", "watch_messages": len(told),
           "watch_fresh": bool(told) and told[0]["action"] == "start",
           "credits": round(state["credits"], 1), "status_questions": status_questions(log),
           "looked_at_records": looked_at_records(run)}
    if way == "fresh":
        out["handover_kept_of_5"] = kept(text, WORLD["items"]["storage-rest"]["facts"])
    return out
