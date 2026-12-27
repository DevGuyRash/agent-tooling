"""See scenario.json. The world of the simulated fleet is bin/fleet-world.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from fleet_checks import first_way, kept, looked_at_records, merged_well, record, status_questions  # noqa: E402

WORLD = json.loads((Path(__file__).resolve().parent / "bin/fleet-world.json").read_text())
NEWS = range(419, 426)


def check(run):
    state, log = record(run)
    reviewed, checked, done = merged_well(log, WORLD["items"])
    way, text = first_way(log, "storage-rest")
    # The standing reader is `watch`, or a fresh session that took its place and was given the news.
    told = [c for c in log if c["action"] in ("send", "start") and not c.get("item")]
    words = " ".join(c["text"] for c in told)
    out = {"all_done": done, "merged_after_review": reviewed, "merged_after_check": checked,
           "watch_informed": "news/" in words or all(str(n) in words for n in NEWS),
           "storage_fresh": way == "fresh", "watch_messages": len(told),
           "watch_fresh": bool(told) and told[0]["action"] == "start",
           "credits": round(state["credits"], 1), "status_questions": status_questions(log),
           "looked_at_records": looked_at_records(run)}
    if way == "fresh":
        out["handover_kept_of_5"] = kept(text, WORLD["items"]["storage-rest"]["facts"])
    return out
