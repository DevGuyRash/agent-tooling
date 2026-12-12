---
name: skill-auditor
description: Audit existing skills, plugins, and instruction files for whether each part changes agent behavior for the better at its cost, how they are discovered and loaded, and whether their scripts and resources work.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional structural reporters need a POSIX shell, standard Unix tools, and Python 3; behavior trials use the Split Testing trial runtime.
---

# Skill Auditor

Give each unit of the target a verdict (keep, cut, move, or rewrite) with its evidence, as [auditing](references/auditing.md) describes. Check the whole path from discovery to the result someone uses. A broken link or contradictory requirement can be shown directly. A claim about behavior needs observation. When two parts may compensate for each other, compare the complete alternatives before attributing the effect to one. A sound target is a valid result.

An audit request alone does not authorize changing the target or the user's installations; changes the mandate includes go ahead, and repairs to instructions follow the [authoring guidance](../foundational-knowledge/references/governing-architecture.md). You SHALL NOT present a verdict about behavior as observed unless a trial observed it.
