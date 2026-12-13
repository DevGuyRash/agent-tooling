# Reproducing and verifying

## Conditions

Match the evidence to the failure. For a stale command, demonstrate the mismatch, correct the authoritative source and run the intended operation from a clean start. Verify that a new consumer following the instruction can finish. The edit alone establishes only that the text changed.

For variable behavior, decide first what would constitute a meaningful change and what the comparison can afford. Choose cases that reproduce the failure conditions and a neighboring success that a repair might break. Interleave the unchanged and proposed conditions. Use the same exposure, realistic stopping rule and independent outcome check for both. If a fixed sequence of three successes matters to the user, test that whole sequence as one outcome. A system failing independently 30% of the time still succeeds three times in a row with probability 0.7³, or 34.3%, in a fixed window. Waiting for a successful streak gives it still more chances. Count misses, retries, incomplete runs and cost.

A failed activation counts against a package being adopted. It cannot establish that wording nobody saw was ineffective. For that narrower question, compare the exposed versions separately. If the apparent fix depends on the host, effort, instructions or a hook, test the combinations that could change the decision. Stop with an unresolved finding when the evidence runs out. A local observation cannot establish a model-wide limitation.

Start each run from a fresh environment that carries the source under test and the task, and nothing written by an earlier run. Where the source serves several hosts or models, a reproduction on one host speaks for that host.

Reproduce a severe incident that is unsafe to repeat in place, such as a destructive command, in a disposable copy of the environment.

## The check

A check reads resulting state (files, commits, remotes, recorded tool calls, the change's own output) in preference to wording. Before relying on it, run a reference behavior that should pass and one that should fail; a check that passes both or fails both measures something else. Then read a sample of real runs against what the check said about them, since real agents do legitimate things the reference behaviors did not, and keep the check where the agent cannot move it. A check can also be wrong about the requirement: counting every mention of "ask" in a repaired skill counts "without asking" as asking. Correct such a check when the requirement shows it wrong, and keep the correction and its reason with the evidence.

Scenarios written for a reproduction are lasting assets. Add the failing scenario to the set that later changes run against, and keep a few scenarios out of development to test whether a change generalizes beyond the cases that shaped it.

## Trials

For agent behavior, run a trial as [Split Testing](../../split-testing/SKILL.md) does: each arm on each scenario in isolated homes and working directories, repeated, interleaved, with checks and an optional blind judge, keeping every run's native record; its runtime does this where it can run, and the host's own means do it where it cannot. The arms are the source before the change, the source after it, and, when the question is whether the source should exist, no source; record whether each run actually read or loaded the source under test, so an unread change is not mistaken for one that failed. Its plan and scenario format are in [trials.md](../../split-testing/references/trials.md).

## How an agent read its instructions

Four kinds of evidence exist, with different weight:

- Exposure. Where available, inspect native records of delivered instructions, skill loads, summaries and tool output. Hosts differ in what they expose. Whether a file existed, whether its text entered the context, and whether the agent said it followed it are three different facts.
- The agent's account at the time. An observation written in the moment records what the agent took its guidance to mean before any outcome was known. It is a self-report, and it covers only what the agent recognized as worth recording.
- A later interview of a forked session. It has the exact context and can state an interpretation, and it remains a self-report. Hosts that keep reasoning private do not disclose it to a fork.
- Replay. Branching before the first relevant exposure allows a controlled comparison. Replay the unchanged and revised instructions under matched conditions. Unchanged reruns give the baseline variation, and a meaning-preserving rewording separates the instruction's content from its wording. Removing an instruction after it has already shaped a plan tests responsiveness to a late edit, not the instruction's influence.

An account that names an instruction as the reason for a behavior is a hypothesis that replay can test.

## Session logs

For a specific incident, `scripts/gather.py PLACE [PLACE ...]` renders the named files or directories. It skips discovery and workspace probes and creates no `workspace.md`. Name files individually if a directory holds unrelated work. Use `--records-only` to require at least one place, even when a caller expands an empty list. This mode rejects `--force`.

For an authorized broad review, running without places samples recent files under home and platform data directories and renders the stores it discovers. To sample other stores while rendering only named places, add `--with-context`. Both paths collect repository facts and scheduled jobs. Discovery has depth, recency and entry limits. Supply missing stores explicitly.

A place may hold JSON Lines (`.jsonl`, `.ndjson`) or JSON files, including gzip, bzip2, xz and zstd compression. A JSON document’s longest list of objects carrying a type, role or time supplies its records. Inspect the raw source when coverage matters. The index and transcripts identify the source, omitted records, labels, unusual metadata and calls. Repeated lines can collapse, and text can be truncated. A label alone cannot establish authorship.

A session is in the window by its own records' times (its latest at or after `--since`, its earliest before the end of `--until`'s day; `--until` takes a date and refuses a time of day, and the midnight after that date is out), not by when its file was last written. A JSON Lines log is skipped without being parsed only if neither its file's time nor its own last record (read from the end of the file) is from `--since` on; a compressed log, which has no end to read cheaply, is not read when its file's time, set when it was compressed, is older, and the index says so; and a file's time decides alone only for a session whose records carry none. With no `--out` it writes to a new private (mode 0700) temporary directory and prints that path; an explicit `--out` that already has content in it is refused unless `--force`. A named run without discovery refuses output containing `index.md`, `sessions` or `workspace.md` even with `--force`. It writes an index that says what each place held, including what it did not read and why and the directories it could not open, one transcript per session named by a hash of its raw log's path, and, during discovery, a workspace file of each repository's branches, worktrees, and stashes, for the working directories the records name and the one it runs in, with the operating system's scheduled jobs, as facts only. It masks token-like strings, keys, bearer/basic/URL credentials, and key=value or JSON-shaped assignments in everything it writes, decoding JSON inside text to mask the values it holds, within bounds its own documentation states; a long run shaped like a name (words joined by hyphens, underscores or dots, none of them token-shaped or a random-looking mix of cases and digits) is left as a pointer, and so is a bare 40- or 64-character hex string (a git SHA, a sha256 digest). Masking recognizes the shapes secrets commonly have; it cannot catch every secret, so the output is as sensitive as the logs it came from.

Some harnesses keep reasoning encrypted, or only as short summaries, so the agent's own account of its interpretation exists only where it wrote one.
