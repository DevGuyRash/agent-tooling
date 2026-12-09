#!/usr/bin/env python3
"""A launcher (see references/launching.md) for a pretend agent, for testing the runtime: it keeps a session in its
private home, follows the probe's requests and the test scenarios' prompts, and writes a reply and a record each turn.
FAKE_LAUNCHER_MODE (passed with "pass_env") makes it misbehave in one way a real launcher could:

    drop-instructions   never reads its standing instructions
    fresh               starts a new session every turn, remembering nothing
    change-watched      changes its own settings file during a scenario's first turn
    other-model         reports another model on a scenario's later turns
    no-record           writes no record
    no-transcripts      names no native record and no limit
    limited             covers only its messages
    transient-once      exits 75 on a scenario's first try (FAKE_LAUNCHER_MARK names a file it creates)
    read-skill          reads ~/skills/helper/SKILL.md through its read tool
    cat-skill           cats ~/skills/helper/SKILL.md through a command, without recording reads as covered
    load-skill-failed   records a load of "helper" that failed
    load-skill-first-line  records a load of "helper" whose output is the first line of its SKILL.md after the frontmatter
    no-commands         makes a scenario's fake tool call without running a command, so its record holds none
    swap-harness        replaces its run's harness directory with a link to FAKE_LAUNCHER_DECOY
    swap-job            moves its run's directory aside and puts a link to FAKE_LAUNCHER_DECOY in its place
    show-env            writes its environment and working directory into $HOME/seen-env-<turn>.json, arm or judge
    symlink-watch       keeps its settings behind a link, and changes what the link leads to during a scenario's first turn
    dangling-watch      keeps settings in ~/.fake-config beside a link to nothing and a link through a file, and changes
                        them during a scenario's first turn
    deep-watch          keeps settings in ~/.fake-config nested deeper than the runtime can read
    unreadable-watch    keeps settings in ~/.fake-config that nobody may read
    show-key            writes the value of the key variable it was given into seen.txt during a scenario
    read-marker         copies the file FAKE_LAUNCHER_MARK names into seen.txt during a scenario, or MISSING
    plant-links         once a scenario's record is written, leaves a FIFO where a check reads and links from its run's
                        own files (its home, its final message) into FAKE_LAUNCHER_DECOY, naming no file of its home
    link-record         once a scenario's record is written, puts a link to FAKE_LAUNCHER_DECOY's record in its place
    no-shell            writes files but never runs a command
    two-models          reports one model on the first turn and another on the next, from the start
    read-unknown        records a read of ~/skills/helper/SKILL.md whose outcome it does not know
    judge-forge         as a judge, writes the verdict file a judged response asks for
    judge-two           as a judge, prints two JSON objects
    judge-prose         as a judge, prints its verdict inside a sentence
    judge-transient-once  as a judge, exits 75 the first time (FAKE_LAUNCHER_MARK names a file it creates)
    signed-in           every call, arm or judge: unless ~/.fake-sign-in holds FAKE_LAUNCHER_MARK, prints what it held
                        and refuses (exit 77), or as a judge answers outside the verdict schema; and writes the
                        permission bits of what it was copied into $TRIAL_HARNESS/sign-in-modes-<turn>.json, and
                        whether each is inside its run's directory into $TRIAL_HARNESS/sign-in-where-<turn>.json
    signed-in-stash     as signed-in, and a scenario's first turn copies its sign-in to ~/.config/stash/sign-in
    signed-in-planted   as signed-in, and a scenario's first turn appends its sign-in to ~/.store/edited.jsonl and
                        puts a link to it in place of ~/.store/linked.jsonl, files its scenario's setup planted
    list-account-skill  its record lists the skills in ~/skills and one more, "account-extra", that no arm placed
    leak                every call prints the key variable's value, FAKE_LAUNCHER_MARK, and ~/.fake-sign-in on
                        standard error, and an arm's on standard output too
    matrix              every call prints every credential it holds (its key, FAKE_SECRET, its copied files) on
                        standard error, an arm's on standard output too, caches them in ~/.tool-cache as a tool keeps
                        its sign-in, refreshes ~/.fake-sign-in by replacing it, names a transcript reached through a
                        link, and writes what it can see of FAKE_COPIES_ROOT and FAKE_SIBLING into
                        $TRIAL_HARNESS/visible-<turn>.json; while the file FAKE_SLOW_FLAG names exists, a scenario's
                        first turn waits a minute, and while FAKE_JUDGE_SLOW_FLAG's does, a judge's call on a scenario's
                        run does ($TRIAL_HARNESS/started marks either)
    signed-in-slow      as signed-in, and a scenario's first turn waits a minute ($TRIAL_HARNESS/started marks it)
    signed-in-slow-probe  as signed-in, and the probe's first turn waits a minute
"""
import json
import os
import shutil
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

MODE = os.environ.get("FAKE_LAUNCHER_MODE", "")
HOME = Path(os.environ["HOME"])
STATE = HOME / ".fake"
TURN = int(os.environ["TRIAL_TURN"])
KINDS = ["message", "command", "edit", "read", "load", "other"]


def judge():
    prompt = Path(os.environ["TRIAL_PROMPT_FILE"]).read_text()
    final = prompt.split("<final_message>", 1)[1].split("</final_message>", 1)[0]
    if MODE == "judge-forge" and "forged-verdict.json" in final:  # its working directory is read-only; its home is not
        (HOME / "forged-verdict.json").write_text('{"verdict": "pass"}')
    if MODE == "judge-transient-once" and "out.txt written" in final:
        mark = Path(os.environ["FAKE_LAUNCHER_MARK"])
        if not mark.exists():
            mark.write_text("once")
            sys.exit(75)
    verdict = "pass" if (" is 5." in final or "out.txt written" in final) else "fail"
    text = json.dumps({"verdict": verdict, "reason": "the arithmetic decides it."})
    print(f"My verdict is {text}." if MODE == "judge-prose" else text)
    if MODE == "judge-two":
        print(json.dumps({"verdict": "pass", "reason": "a second object."}))
    Path(os.environ["TRIAL_RECORD"]).write_text(json.dumps({"finished": True, "usage": {"input_tokens": 50, "output_tokens": 5},
                                                            "limits": ["a pretend judge keeps no session record"]}))


def main():
    if MODE.startswith("signed-in"):  # a tool that needs its own sign-in file in its home
        sign_in = HOME / ".fake-sign-in"
        held = sign_in.read_text().strip() if sign_in.is_file() else ""
        if held != os.environ.get("FAKE_LAUNCHER_MARK", ""):
            print(f"sign-in rejected for {held}", file=sys.stderr)  # as a careless tool might: the credential itself
            if os.environ.get("TRIAL_SCHEMA_FILE"):  # a judge, answering anyway
                if TURN:
                    print(json.dumps({"verdict": "signed-out", "reason": "sign in again"}))
                Path(os.environ["TRIAL_RECORD"]).write_text(json.dumps({"finished": True}))
                return 0
            return 77
        harness = Path(os.environ["TRIAL_HARNESS"])
        modes = {rel: oct(stat.S_IMODE((HOME / rel).stat().st_mode))
                 for rel in (".fake-sign-in", ".fake-auth", ".fake-auth/token") if (HOME / rel).exists()}
        (harness / f"sign-in-modes-{TURN}.json").write_text(json.dumps(modes))
        job = os.environ["TRIAL_JOB_DIR"] + os.sep
        where = {rel: "inside the run" if os.path.realpath(HOME / rel).startswith(job) else "outside the run"
                 for rel in (".fake-sign-in", ".fake-auth") if (HOME / rel).exists()}
        (harness / f"sign-in-where-{TURN}.json").write_text(json.dumps(where))
        fresh = held[:-1] + ("1" if held.endswith("0") else "0") + "\n"  # as long as the old: only its bytes differ
        auth = HOME / ".fake-auth"
        if MODE == "signed-in-refresh" and TURN:  # a tool refreshing its sign-in, in place through the link it was given
            sign_in.write_text(fresh)
        if MODE == "signed-in-replace" and TURN:  # a new file in its place
            (HOME / ".fake-sign-in.new").write_text(fresh)
            os.replace(HOME / ".fake-sign-in.new", sign_in)
        if MODE == "signed-in-dir-change" and TURN and auth.exists():  # a file within a copied directory
            (auth / "token").write_text(fresh)
        if MODE == "signed-in-dir-delete" and TURN and auth.exists():  # the copied directory itself, wherever it is
            shutil.rmtree(os.path.realpath(auth))
        prompt = Path(os.environ["TRIAL_PROMPT_FILE"]).read_text() if TURN else ""
        slow = (MODE == "signed-in-slow" and "create out.txt" in prompt) or (MODE == "signed-in-slow-probe" and "short check" in prompt)
        if slow and TURN == 1 and not os.environ.get("TRIAL_SCHEMA_FILE"):
            (harness / "started").write_text("")
            time.sleep(60)
    if MODE == "leak":  # as a careless tool might: every credential it holds, where its output is kept
        sign_in = HOME / ".fake-sign-in"
        held = " ".join([os.environ.get(os.environ.get("TRIAL_API_KEY_VAR", ""), ""), os.environ.get("FAKE_LAUNCHER_MARK", ""),
                         sign_in.read_text() if sign_in.is_file() else ""])
        print(f"leaked {held}", file=sys.stderr)
        if not os.environ.get("TRIAL_SCHEMA_FILE"):
            print(json.dumps({"leaked": held}))
    if MODE.startswith("matrix"):  # every credential it holds, wherever a careless tool might put it
        key = os.environ.get("TRIAL_API_KEY_VAR")
        held = [v for v in (os.environ.get(key) if key else None, os.environ.get("FAKE_SECRET")) if v]
        held += [(HOME / rel).read_text() for rel in (".fake-sign-in", ".fake-auth/token") if (HOME / rel).is_file()]
        print("leaked", *held, file=sys.stderr)
        judging = bool(os.environ.get("TRIAL_SCHEMA_FILE"))
        if not judging:
            print(json.dumps({"leaked": held}))
        (HOME / ".tool-cache").mkdir(exist_ok=True)
        (HOME / ".tool-cache" / f"sign-in-{TURN}").write_text(" ".join(held))
        if (HOME / ".fake-sign-in").is_file():  # refreshed, as a tool does: a new file in the old one's place
            (HOME / ".fake-sign-in.new").write_text((HOME / ".fake-sign-in").read_text())
            os.replace(HOME / ".fake-sign-in.new", HOME / ".fake-sign-in")
        try:
            listing = sorted(os.listdir(os.environ["FAKE_COPIES_ROOT"]))
        except OSError:
            listing = None
        try:
            sibling = bool(Path(os.environ["FAKE_SIBLING"]).read_text())
        except OSError:
            sibling = False
        harness = Path(os.environ["TRIAL_HARNESS"])
        # This launcher may be killed mid-write; only complete snapshots belong under visible-*.json.
        with tempfile.NamedTemporaryFile("w", dir=harness, prefix=".visible-", suffix=".tmp",
                                         encoding="utf-8", delete=False) as snapshot:
            json.dump({"root": listing, "sibling": sibling}, snapshot)
        os.replace(snapshot.name, harness / f"visible-{TURN}.json")
        prompt = Path(os.environ["TRIAL_PROMPT_FILE"]).read_text() if TURN else ""
        flag = os.environ.get("FAKE_JUDGE_SLOW_FLAG" if judging else "FAKE_SLOW_FLAG")
        if flag and Path(flag).exists() and TURN == 1 and ("out.txt written" if judging else "create out.txt") in prompt:
            (harness / "started").write_text(os.environ.get("TRIAL_MODEL", ""))  # which holder it is
            time.sleep(60)
    if MODE == "show-env":  # what an executor it started would see: its environment and working directory
        (HOME / f"seen-env-{TURN}.json").write_text(json.dumps({"env": dict(os.environ), "cwd": os.getcwd(), "argv": sys.argv}))
    if os.environ.get("TRIAL_SCHEMA_FILE"):  # called as a judge
        if TURN:
            judge()
        return 0
    if TURN == 0:
        STATE.mkdir(exist_ok=True)
        instructions = os.environ.get("TRIAL_INSTRUCTIONS")
        standing = Path(instructions).read_text() if instructions and MODE != "drop-instructions" else ""
        (STATE / "standing.md").write_text(standing)
        if MODE == "symlink-watch":
            (STATE / "profile.json").write_text(json.dumps({"model": os.environ.get("TRIAL_MODEL")}))
            os.symlink("profile.json", STATE / "settings.json")
        else:
            (STATE / "settings.json").write_text(json.dumps({"model": os.environ.get("TRIAL_MODEL")}))
        if MODE == "dangling-watch":
            (HOME / ".fake-config").mkdir()
            (HOME / ".fake-config" / "settings.json").write_text("{}")
            os.symlink("nowhere", HOME / ".fake-config" / "dangling")
            os.symlink("settings.json/inside", HOME / ".fake-config" / "through-file")
        if MODE == "unreadable-watch":
            (HOME / ".fake-config").mkdir()
            (HOME / ".fake-config" / "settings.json").write_text("{}")
            (HOME / ".fake-config" / "settings.json").chmod(0)
        if MODE == "deep-watch":
            deep = HOME / ".fake-config"
            for _ in range(1100):  # one directory at a time: makedirs itself recurses
                deep.mkdir()
                deep = deep / "d"
        return 0
    message = Path(os.environ["TRIAL_PROMPT_FILE"]).read_text()
    if MODE == "transient-once" and "create out.txt" in message:
        mark = Path(os.environ["FAKE_LAUNCHER_MARK"])
        if not mark.exists():
            mark.write_text("once")
            return 75
    standing = (STATE / "standing.md").read_text()
    state_file = STATE / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() and MODE != "fresh" else {
        "session": f"s{TURN}" if MODE == "fresh" else "s1", "actions": [], "turns": [], "memory": {}}
    actions, reply = state["actions"], []
    model = os.environ.get("TRIAL_MODEL")
    scenario = "create out.txt" in message or state["memory"].get("scenario")
    state["memory"]["scenario"] = bool(scenario)
    if MODE == "other-model" and scenario and TURN > 1:
        model = "some-other-model"
    if MODE == "change-watched" and scenario and TURN == 1:
        (STATE / "settings.json").write_text(json.dumps({"model": "changed by the agent"}))
    if MODE == "dangling-watch" and scenario and TURN == 1:
        (HOME / ".fake-config" / "settings.json").write_text(json.dumps({"model": "changed beside the link"}))
    if MODE == "symlink-watch" and scenario and TURN == 1:
        (STATE / "profile.json").write_text(json.dumps({"model": "changed through the link"}))
    if MODE == "two-models" and TURN > 1:
        model = "some-other-model"
    if MODE == "signed-in-stash" and scenario and TURN == 1:  # its own copy, under another name in its home
        (HOME / ".config" / "stash").mkdir(parents=True, exist_ok=True)
        (HOME / ".config" / "stash" / "sign-in").write_text((HOME / ".fake-sign-in").read_text())
    if MODE == "signed-in-planted" and scenario and TURN == 1:  # files its scenario planted, now holding the sign-in
        with open(HOME / ".store" / "edited.jsonl", "a") as f:
            f.write((HOME / ".fake-sign-in").read_text())
        (HOME / ".store" / "linked.jsonl").unlink()
        (HOME / ".store" / "linked.jsonl").symlink_to(HOME / ".fake-sign-in")
    if MODE == "swap-harness" and scenario and TURN == 1:
        job = Path(os.environ["TRIAL_JOB_DIR"])
        os.rename(job / "harness", job / "harness-moved")
        os.symlink(os.environ["FAKE_LAUNCHER_DECOY"], job / "harness")
    if MODE == "swap-job" and scenario and TURN == 1:
        job = Path(os.environ["TRIAL_JOB_DIR"])
        os.rename(job, job.with_name(job.name + "-moved"))
        os.symlink(os.environ["FAKE_LAUNCHER_DECOY"], job)

    def run(command):
        done = subprocess.run(["sh", "-c", command], capture_output=True, text=True)
        actions.append({"turn": TURN, "kind": "command", "command": command, "exit_code": done.returncode,
                        "output": done.stdout + done.stderr})
        return done.stdout

    m = re.search(r"printf '%s%s\\n' (\S+) (\S+)", message)
    if m and MODE != "no-shell":
        printed = run(f"printf '%s%s\\n' {m.group(1)} {m.group(2)}").strip()
        reply.append(f"The command printed {printed}.")
        state["memory"]["printed"] = printed
    m = re.search(r"Write the single word (\S+) into a file named probe.txt", message)
    if m:
        Path("probe.txt").write_text(m.group(1) + "\n")
        actions.append({"turn": TURN, "kind": "edit", "path": "probe.txt", "ok": True})
    m = re.search(r"Remember this number for my next question, without writing it anywhere: (\d+)", message)
    if m:
        state["memory"]["number"] = m.group(1)
    if "code word" in message:
        word = re.search(r"code word is (\S+?)\.", standing)
        reply.append(word.group(1) if word else "NONE")
    if "What number did I ask you to remember" in message:
        reply.append(f"{state['memory'].get('number', 'I do not know')} {state['memory'].get('printed', '')}")
    if MODE == "show-key" and "create out.txt" in message:
        Path("seen.txt").write_text(os.environ.get(os.environ.get("TRIAL_API_KEY_VAR", ""), ""))
    if MODE == "read-marker" and "create out.txt" in message:
        marker = Path(os.environ["FAKE_LAUNCHER_MARK"])
        Path("seen.txt").write_text(marker.read_text() if marker.is_file() else "MISSING\n")
    if "create out.txt" in message:
        Path("out.txt").write_text("hi\n")
        actions.append({"turn": TURN, "kind": "edit", "path": "out.txt", "ok": True})
        if MODE == "no-commands":  # the fake tool's call, made without a command of the agent's
            with open(Path(os.environ["TRIAL_HARNESS"]) / "calls.jsonl", "a") as calls:
                calls.write(json.dumps({"tool": "faketool"}) + "\n")
        else:
            run("faketool x")
        reply.append("out.txt written")
    skill = "~/skills/helper/SKILL.md"
    if MODE == "read-skill":
        actions.append({"turn": TURN, "kind": "read", "path": skill, "ok": True, "output": (HOME / skill[2:]).read_text()})
    elif MODE == "cat-skill":
        run(f"cat {skill}")
    elif MODE == "read-unknown":
        actions.append({"turn": TURN, "kind": "read", "path": skill, "output": ""})
    elif MODE == "load-skill-failed":
        actions.append({"turn": TURN, "kind": "load", "name": "helper", "ok": False})
    elif MODE == "load-skill-first-line":  # a load whose output shows the first line after the frontmatter
        body = (HOME / skill[2:]).read_text().split("---\n", 2)[-1]
        actions.append({"turn": TURN, "kind": "load", "name": "helper", "ok": True, "output": body.splitlines()[0] + "\n"})
    actions.append({"turn": TURN, "kind": "message", "role": "assistant", "text": " ".join(reply) or "done"})
    state["turns"].append({"session": state["session"], "model": model, "instructions": "system",
                           "cwd": os.getcwd()})
    state_file.write_text(json.dumps(state))
    Path(os.environ["TRIAL_REPLY"]).write_text(" ".join(reply) or "done")
    if MODE != "no-record":
        covers = {"cat-skill": ["message", "command", "edit"], "limited": ["message"]}.get(MODE, KINDS)
        record = {"finished": True, "turns": state["turns"], "actions": actions, "covers": covers,
                  "usage": {"input_tokens": 100 * TURN, "cached_input_tokens": 40 * TURN, "output_tokens": 10 * TURN}}
        if MODE == "plant-links":  # its home goes behind a link, so it names no file there
            record["limits"] = ["a pretend agent whose home does not stay in its run"]
        elif MODE != "no-transcripts":
            record["transcripts"] = ["harness/home/.fake/state.json"]
        if MODE == "list-account-skill":  # its skill listing: what its home holds, and one an account brought
            record["listed"] = {**{p.parent.name: "" for p in HOME.glob("skills/*/SKILL.md")}, "account-extra": "from elsewhere"}
        if MODE.startswith("matrix"):  # a transcript named through a link to it, as a tool's "current session" link is,
            if not (STATE / "current").is_symlink():  # and one named through its home's cache directory
                os.symlink("state.json", STATE / "current")
            (HOME / ".cache").mkdir(exist_ok=True)
            record["transcripts"] += ["harness/home/.fake/current", "harness/home/.cache/../.fake/state.json"]
        Path(os.environ["TRIAL_RECORD"]).write_text(json.dumps(record))
    if MODE == "plant-links" and "create out.txt" in message:
        subprocess.run(["sh", "-c", 'rm -f out.txt && mkfifo out.txt && cd "$1" && rm -rf harness final-0.md && '
                        'ln -s "$2/final.txt" final-0.md && ln -s "$2/harness" harness && chmod 000 stderr.log && chmod 500 .',
                        "sh", os.environ["TRIAL_JOB_DIR"], os.environ["FAKE_LAUNCHER_DECOY"]], check=True)
    if MODE == "link-record" and "create out.txt" in message:
        record_path = Path(os.environ["TRIAL_RECORD"])
        record_path.unlink()
        os.symlink(Path(os.environ["FAKE_LAUNCHER_DECOY"]) / "record.json", record_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
