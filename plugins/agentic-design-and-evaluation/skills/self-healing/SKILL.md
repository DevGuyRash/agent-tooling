---
name: self-healing
description: Diagnose and repair recurring agent failures, wasted work and serious incidents from session evidence. During a task, when an instruction fails, a user correction exposes a recurring mistake or a completion claim fails verification, check local observations for that problem. Record a first material occurrence. After the task, resolve a recurrence or serious incident at its source within the original scope. Also use for an explicit review of agent sessions.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional scripts/gather.py needs Python 3.9+ and Git. It reads local JSON Lines and JSON session records, including supported compressed formats.
---

# Self-Healing

Protect the requested outcome first. During ordinary work, record a problem that could matter again. When the same problem recurs across distinct sessions or one incident is serious enough on its own, address it after the task, or sooner if it blocks the task. A direct request for a healing pass starts with the scope the user gives.

## Observations

Look in the workspace’s local working records under `observations/`, outside deliverables. Keep one note per open problem. Record what happened and what was expected, the relevant instruction or evidence with its source and your interpretation, then what you did. Keep explanations separate from observations. Use short, safe excerpts. A clarification may simply change the goal. A retry or fork that repeats an earlier record adds no independent occurrence.

## A healing pass

For an automatic pass, investigate just that problem. Use a fresh agent where available and authorized, otherwise do it here. The pass inherits the task’s limits. Keep the work in this turn and report the result. A pass handles its own verification without launching another pass on itself. [Running a pass](references/running-passes.md) covers the handoff and user-requested scheduling.

**Evidence.** Start with the original request, the relevant session records and the resulting state. Distinguish the user’s words from automation, injected notes and agent proposals, even in user-role messages. Check reported completion against what was delivered. A finding names its sessions and observations before explaining the cause. A repeated symptom alone does not locate it.

For a broad session review, cover the stores and time range the request includes. [The gatherer](scripts/gather.py) renders local records, repository facts and scheduled jobs. [Session logs](references/reproducing-and-verifying.md#session-logs) describes selection, omitted records and privacy limits. Read the relevant originals, including gaps in the gatherer’s coverage. For a local incident with sufficient evidence, use it directly.

**Repair.** Establish what is still intended from the user’s words, source history and working behavior. Correct a demonstrated defect at its maintained source, removing obsolete guidance there. If the check measures the wrong thing, fix it against independent expectations before judging the repair. Preserve valid requirements. When a fix shifts the failure, reconsider the shared design or premise.

Distinguish missing instructions, failed discovery, inaccessible context, misunderstood guidance and a tool that cannot deliver the result. Check what actually reached the executor. For an intermittent behavior claim, [compare](../split-testing/SKILL.md) the unchanged and proposed systems under matched conditions, with a baseline omitting optional support when deciding whether to retain it. Fix the observation budget, failure definition and decision rule in advance. Count all attempts. Verify the user’s path and a neighboring case that should keep working. Retain a regression case for a demonstrated failure. [Reproducing and verifying](references/reproducing-and-verifying.md) covers isolation, checks and attribution.

**Closure.** Close a resolved observation with its evidence. Mark a deliberate decision to leave the source unchanged with the reason. If evidence or authority is insufficient, retain the open problem with exactly what would resolve it. Resume when that changes. Only report a repair as effective where the evidence supports it. Keep local incidents in local records. A public research claim needs transferable evidence and its own authorization.

**Authority and delivery.** Preserve the user’s control over permission rules and sources they maintain verbatim. Propose changes to them with evidence. Within the mandate, deliver supported changes together on a `heal` branch per repository following its checks and conventions, unless the user asks for less. Account for consequences the problem left behind and report consequential findings first. A clean review leaves no new work.
