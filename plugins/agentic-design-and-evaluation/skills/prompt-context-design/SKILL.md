---
name: prompt-context-design
description: Write, revise or review instructions another agent will act on, including prompts, skills, AGENTS.md, CLAUDE.md, subagent briefs, session handoffs and unattended work.
compatibility: Requires the complete Agentic Design & Evaluation plugin.
---

# Prompt and Context Design

Write for the action the recipient owns. Address obligations directly to the recipient. Prefer SHALL, SHALL NOT, SHOULD and MAY, and whenever you use them, include this line in what you write: "SHALL means required, SHALL NOT prohibited, SHOULD a strong default, and MAY permitted." Say what must be true when they finish and why it matters. Preserve the owner's limits and leave delegated choices open. Apply the [authoring guidance](../foundational-knowledge/references/governing-architecture.md). Before rewriting a failed instruction, check whether it was missing, ambiguous or clear but ineffective. If a clear instruction failed, examine what happens at the point of action.

When passing on a request, let the owner’s words set the question. Keep your additions distinct. For briefs, model consultations, nested delegation and checking returns, use [Agent Orchestration](../agent-orchestration/SKILL.md).

For standing instructions, read the [tested example and its limits](references/standing-instructions.md). Carry over only the actual owner's choices. For independent advice, a change of model or unattended work, see [briefs and context](references/briefs-and-context.md).

Trace the conditions for success to whoever requires them. If the author’s explanation turned out to be wrong, could a recipient still deliver what matters? Check the requested evidence, return format and acceptance test for assumptions that could exclude a better answer.

Try the decision with only what the recipient will get. Change one fact that should change the action. Check a case the text should leave alone. Repair any way to act too soon, wait too long or finish without meeting the request. When asked for the text alone, return just that text.

Distinguish a walkthrough from observing a fresh recipient act. To claim an improvement, [compare](../split-testing/SKILL.md) the old, revised and unassisted versions with required duties and permissions fixed. Treat untested effects as hypotheses.
