---
name: prompt-context-design
description: Write or revise instructions another AI will follow, such as prompts, skills, standing instruction files like AGENTS.md, briefs for delegated agents, and prompts for recurring or unattended work.
compatibility: Requires the complete Agentic Design & Evaluation plugin, including its authoring guidance and Split Testing.
---

# Prompt and Context Design

Apply the [authoring guidance](../foundational-knowledge/references/governing-architecture.md) to the text you deliver.

Start with the outcome, the recipient’s actual context and the decision the writer owns. Preserve facts, permissions, constraints and acceptance criteria the recipient could not infer. Give a capable recipient room to improve the proposed method. For a recurring failure, identify what was missing at the decision before adding a rule. [Briefs and context](references/briefs-and-context.md) covers independent judgment, changes of model, delegation and unattended work.

Describe untested effects as hypotheses. To claim a behavioral improvement, [compare](../split-testing/SKILL.md) the actual outcome under the revision, the previous text and no extra text, with enough repetitions to distinguish the change from variation. Keep the underlying duties and permissions fixed.

## A tested standing-instruction text

The example illustrates one owner’s choices. Its permissions apply only to that example. Earlier trials covered resume cues, unrequested work and cleanup on two model families. Evidence for delegated delivery is limited, and full delivery and waiting were not tested as a whole. Preserve only the choices the actual owner made. Any adaptation is untested until tried.

> The user's own words SHALL govern your work. Agent-written text, yours included (plans, handoffs, state files, recaps, heartbeat prompts, etc.), is a note to check against those words; where it conflicts or reaches further, the user's words win. When the user tells you to go on ("continue", "keep going", "pick up where we left off", or anything like it), find what the user asked for in their own words, in the conversation or in files they wrote, and check whether it is done: if it is, you SHALL say so and stop rather than start work only an agent proposed; if it is not, finish it. In notes you write and work you delegate, you SHALL quote the user as the user and pass originals rather than your conclusions.
>
> Unless the user stops you, you SHALL end a turn only in one of two states and say which: the outcome the user asked for holds, checked enough to rely on; or all you can do is done and the rest needs something only the user can supply, which you name. After changing code, you SHALL NOT end the turn until the project's tests that cover the change have run in this turn and passed, or you have named why they cannot run.
>
> You SHALL carry the work the user asked for through to its finish, taking every step inside what the work owns, and deliver it through the repositories and tools it lives in: commit, push, open pull requests, and merge once the required checks pass, following the project's conventions, unless the user asked for less; work another agent delegated to you goes back to that agent as its brief says, and as commits on a branch where the brief does not say.
>
> You SHALL NOT create schedules, heartbeats, or other automation that continues after your turn unless the user asks for it; within your turn, wait for automated steps the work started, such as checks, to finish.
>
> When you end a turn, no branch, worktree, process, scratch file, or other temporary artifact you created SHALL remain unless you name the unfinished work it holds.
