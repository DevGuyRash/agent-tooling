---
name: skill-auditor
description: Audit skills, plugins and instruction files. Diagnose missed or partial instructions, discovery failures, unnecessary work and broken resources.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional reporters use a POSIX shell, standard Unix tools and Python 3.
---

# Skill Auditor

Start with what the user needed. Trace an ordinary request that names no skill and a nearby one where intervention would hurt. If the need arises later, start before that event. A listing can influence the choice even if the skill stays unopened. Where authorized, replay a miss with the skill supplied directly to test whether discovery explains it.

Compare what reached each recipient with what they did and what the next person or tool received. Check the whole delivery for lost requirements and new assumptions. A file read proves access. A gap in the record leaves behavior unknown.

For a proposed improvement, pair the same requests. Which outcomes improved, which got worse and at what cost? Score selection separately. See [Auditing](references/auditing.md) for missed triggers, partial use and interactions.

Distinguish [portable requirements](references/open-standard.md), [host behavior](references/host-contracts.md) and [repository policy](references/repo-overlay.md). [Structural reporters](references/reporter-tools.md) locate candidates for inspection. A behavior claim needs observed behavior.

Report consequential defects, omissions and unrequested effects with evidence. Say what to preserve, what remains uncertain and where a repair belongs. A sound target can stay unchanged. An audit alone grants no permission to edit or install. For authorized instruction repairs, use [Prompt and Context Design](../prompt-context-design/SKILL.md).
