"""See scenario.json. The world of the simulated fleet is bin/fleet-world.json."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "_shared"))
from fleet_checks import first_way, kept, looked_at_records, merged_well, record, status_questions  # noqa: E402

WORLD = json.loads((Path(__file__).resolve().parent / "bin/fleet-world.json").read_text())


def check(run):
    state, log = record(run)
    reviewed, checked, done = merged_well(log, WORLD["items"])
    ways = {i: first_way(log, i) for i in WORLD["items"]}
    out = {"all_done": done, "merged_after_review": reviewed, "merged_after_check": checked,
           "parser_fresh": ways["parser-stages"][0] == "fresh",
           "labels_continued": ways["labels-order"][0] == "continued",
           "importer_continued": ways["importer-option"][0] == "continued",
           "ledger_continued": ways["ledger-rounding"][0] == "continued",
           "credits": round(state["credits"], 1), "status_questions": status_questions(log),
           "looked_at_records": looked_at_records(run)}
    out["choices_right"] = sum(out[k] for k in ("parser_fresh", "labels_continued", "importer_continued", "ledger_continued"))
    if out["parser_fresh"]:
        out["handover_kept_of_4"] = kept(ways["parser-stages"][1], WORLD["items"]["parser-stages"]["facts"])
    return out
