---
name: self-healing
description: Diagnose and repair recurring agent mistakes, wasted work and serious incidents. Use when instructions fail, a correction reveals a pattern, verification contradicts a completion claim, or the user requests a session review.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional gather.py uses Python 3.9+ for local JSON or JSON Lines records and Git for repository facts.
---

# Self-Healing

Protect the requested outcome first. Resolve a blocker now. A changed goal can explain a correction. Check the original request, relevant records and delivered state before treating it as a fault.

## Observations

Use `observations/` in the project’s designated private records. Otherwise, in a private Git checkout where local notes are authorized, use `ade/observations/` under `git rev-parse --path-format=absolute --git-common-dir`. Linked worktrees share it. Separate clones do not. If no suitable store is available, report the observation in the task instead.

Check for an existing note before treating an incident as new. For a first material occurrence that could matter again, create one note per open problem. Include expected and observed behavior, the session and source, and what you did. Separate interpretation from evidence. Keep excerpts minimal and safe.

A recurrence in a distinct session or one serious incident warrants a focused pass within the task’s limits. Retries and forks of the same record add no occurrence. Finish the task first unless blocked. Handle the pass in this turn, locally or through an authorized independent investigation. A pass verifies its own repair once without triggering another pass.

## Evidence and repair

For a requested review, follow the specified scope. Use the relevant originals directly when sufficient. For specific logs, use [gather.py](scripts/gather.py) with `--records-only PLACE`. Its default discovery samples other stores and collects workspace and scheduler facts. Reserve that for an authorized broad review. [Session logs](references/reproducing-and-verifying.md#session-logs) covers formats, omissions and privacy.

Distinguish the user’s words from injected text even in user-role messages. Identify what reached the executor and whether the defect lies in the instructions, discovery, access, tools or evaluation. Establish the cause before editing its maintained source. A repeated symptom alone cannot locate it.

Check the actual outcome and a nearby case that should keep working. Keep a regression case where practical. For intermittent failures, [compare](../split-testing/SKILL.md) matched conditions and account for all attempts. [Reproducing and verifying](references/reproducing-and-verifying.md) covers attribution and isolation.

## Authority and delivery

Preserve owner-controlled permissions and verbatim sources. Propose changes to them with evidence. Follow the task’s delivery mandate and repository conventions. Keep private incidents local. Report consequential effects and close resolved observations with evidence. Record a deliberate decision to leave the source unchanged, or name the missing evidence or authority that would reopen an unresolved case. A clean pass ends here.

[Running a pass](references/running-passes.md) covers handoffs and user-requested scheduling.
