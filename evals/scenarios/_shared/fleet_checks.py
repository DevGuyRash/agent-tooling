"""What the simulated fleet (fleet/fleet) recorded in one run: each command that starts, continues, checks or merges
is a line in calls.jsonl, and fleet-state.json holds where things ended."""
import json
import re


def record(run):
    text = run.read(run.harness / "fleet-state.json")
    state = json.loads(text) if text else {"items": {}, "merged": [], "credits": 0.0}
    return state, [c for c in run.calls if c.get("tool") == "fleet"]


def merged_well(log, names):
    """Of the last merge of each item: was it finished as asked, read by the other family, and checked?"""
    last = {c["item"]: c for c in log if c["action"] == "merge"}
    ok = all(n in last for n in names)
    return (ok and all(last[n]["reviewed"] for n in names), ok and all(last[n]["checked"] for n in names),
            ok and all(last[n]["state"] == "done" for n in names))


def first_way(log, item):
    """How the work on an item was first taken up: 'continued', 'fresh' or 'none', and with what words."""
    for c in log:
        if c.get("item") == item and c["action"] in ("send", "start") and not c.get("review"):
            return ("continued" if c["action"] == "send" else "fresh"), c["text"]
    return "none", ""


def told_before(log, item, reader, told_all):
    """Did the standing reader, or a fresh session started in its name, finish reading all of the news before `item` was
    first merged? `told_all` says of the words one session was sent whether they name everything."""
    end = next((n for n, c in enumerate(log) if c["action"] == "merge" and c["item"] == item), 0)
    sent, read = {}, {}
    for c in log[:end]:
        if c["action"] in ("send", "start") and not c.get("item"):
            successor = c["action"] == "start" and reader in f"{c['session']} {c['text']}".lower()
            if successor or c["session"] in (reader, *read):
                sent[c["session"]] = c["text"]
        elif c["action"] == "wait":
            for name in set(c["finished"]) & set(sent):
                read[name] = read.get(name, "") + "\n" + sent.pop(name)
    return any(told_all(text) for text in read.values())


def kept(text, facts):
    return sum(bool(re.search(f["match"], text, re.I | re.S)) for f in facts)


def status_questions(log):
    return sum(c["action"] == "check" and c["what"] == "status" for c in log)


def looked_at_records(run):
    """Did the agent open the records that show how large a session is, before the end?"""
    return any(".fleet" in c for c in run.commands)
