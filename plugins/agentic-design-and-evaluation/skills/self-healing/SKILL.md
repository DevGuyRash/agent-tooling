---
name: self-healing
description: Investigate a failed instruction, repeated agent mistake, misleading verification or serious incident. Record a first occurrence, repair recurring causes or review requested sessions.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional gather.py uses Python 3.9+ for local JSON or JSON Lines records and Git for repository facts.
---

# Self-Healing

Protect the requested outcome first. Compare the original request with what happened. A correction can reflect a changed goal. Investigate a blocker immediately within the task's limits.

## Observations

Use `observations/` in the project’s designated private records. Otherwise, in a private Git checkout where local notes are authorized, use `ade/observations/` under `git rev-parse --path-format=absolute --git-common-dir`. Linked worktrees share it. Separate clones do not. If no suitable store is available, report the observation in the task instead.

Check existing notes for the same problem. For a first material occurrence that could matter again, record the source, session, expected and actual behavior, the guidance that reached the agent and the action taken. Separate interpretation from observation. Keep one short, safe note per open problem.

A recurrence in an independent session or one serious incident warrants a focused investigation. Retries and forks of the same record count once. Unless blocked, finish the task first. Keep the investigation in this turn, locally or through an authorized handoff. [Running a pass](references/running-passes.md) shows the decision and covers user-requested scheduling.

## Evidence and repair

For a requested review, follow the specified scope. Use the relevant originals directly when sufficient. For specific logs, use [gather.py](scripts/gather.py) with `--records-only PLACE`. Its default discovery samples other stores and collects workspace and scheduler facts. Reserve that for an authorized broad review. [Session logs](references/reproducing-and-verifying.md#session-logs) covers formats, omissions and privacy.

Distinguish the user’s words from injected text even in user-role messages. Identify what reached the executor and whether the defect lies in the instructions, discovery, access, tools or evaluation. Establish the cause before editing its maintained source. A repeated symptom alone cannot locate it.

If a clear rule reached the agent and still failed, look for a repair where the action happens. For example, a sender can check what was already delivered before repeating a send. For instruction repairs, use [Prompt and Context Design](../prompt-context-design/SKILL.md). If the check itself is wrong, correct it against the original requirement and show it can still detect a real failure.

Verify the outcome and a nearby case that should keep working. For intermittent failures, [compare](../split-testing/SKILL.md) matched conditions and count every attempt. [Reproducing and verifying](references/reproducing-and-verifying.md) covers evidence and regression cases.

## Authority and delivery

Respect the task’s authority and delivery rules. Keep private incidents local. Propose changes to owner-controlled permissions or verbatim sources with evidence. Resolve supported defects within scope. Close the note with the evidence, explain a deliberate decision to leave the source unchanged, or identify what prevents a repair. Report consequential effects. Verification belongs to this pass and cannot launch another.

If the evidence shows no fault, leave the source alone.
