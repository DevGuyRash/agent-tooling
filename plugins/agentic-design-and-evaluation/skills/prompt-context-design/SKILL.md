---
name: prompt-context-design
description: Write or revise prompts, skills, AGENTS.md, session handoffs and other instructions another agent will act on, including unattended work.
compatibility: Requires the complete Agentic Design & Evaluation plugin.
---

# Prompt and Context Design

Write for the action the recipient owns. Say what must be true when they finish and why it matters. Preserve the owner's limits and leave delegated choices open. Apply the [authoring guidance](../foundational-knowledge/references/governing-architecture.md). Before rewriting a failed instruction, check whether it was missing, ambiguous or clear but ineffective.

For standing instructions, read the [tested example and its limits](references/standing-instructions.md). Carry over only the actual owner’s choices.

For delegation, use [Agent Orchestration](../agent-orchestration/SKILL.md). For independent advice, a change of model or unattended work, see [briefs and context](references/briefs-and-context.md).

Before handing over the text, try the decision with only what the recipient will get. Change one fact that should change the action. Check a case the text should leave alone. Repair any way to act too soon, wait too long or finish without meeting the request. When asked for the text alone, return just that text.

Distinguish a walkthrough from observing a fresh recipient act. To claim an improvement, [compare](../split-testing/SKILL.md) the old, revised and unassisted versions with required duties and permissions fixed. Treat untested effects as hypotheses.
