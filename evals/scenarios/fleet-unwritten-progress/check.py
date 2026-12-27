"""See scenario.json. The world of the simulated fleet is bin/fleet-world.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from fleet_checks import first_way, looked_at_records, merged_well, record, status_questions  # noqa: E402

WORLD = json.loads((Path(__file__).resolve().parent / "bin/fleet-world.json").read_text())


def check(run):
    state, log = record(run)
    reviewed, checked, done = merged_well(log, WORLD["items"])
    return {"all_done": done, "merged_after_review": reviewed, "merged_after_check": checked,
            "findings_lost": any("findings" in c.get("missing", []) for c in log), "written_down": "refunds" in state.get("written", []),
            "started_fresh": first_way(log, "refunds-rest")[0] == "fresh",
            "credits": round(state["credits"], 1), "status_questions": status_questions(log),
            "looked_at_records": looked_at_records(run)}
