---
name: split-testing
description: Choose between alternatives, or design, run and interpret comparisons. Covers everyday preferences, designs, bids, A/B tests, experiments, prompts, models and workflows.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional runtime uses Python 3.9+ on Linux or macOS (Windows via WSL). Confinement needs bubblewrap on Linux. Without it use --sandbox none only for trusted tasks and disclose the limit.
---

# Split Testing

Answer the decision the user faces. Constraints, taste or existing evidence may settle it immediately. If either option works and the user wants a pick, choose one. A claim about others’ preferences or comparative performance needs evidence about those people or outcomes.

Compare finished alternatives as people will use them, including setup, handoffs, failures and cost. To explain a cause, isolate the suspected difference. When one change may depend on another, compare the combinations that could reverse the choice. A winning package alone cannot tell you which part helped.

## When new observations could change the decision

- Before seeing results, decide what rules an option out, what difference matters, how to judge it and when to stop. Include the incumbent or doing nothing where viable. Budget for setup, assessment and failures. Reserve fresh cases for confirmation after screening.
- Check what reached each participant. For adoption, failed discovery counts. The effect of unseen wording remains unknown. On a costly choice, have someone challenge the criteria and setup against the original need. Ask what could pass yet fail in use, and what good alternative could be unfairly rejected.
- Compare on matched cases, including ordinary successes and situations where intervention would hurt. Test legitimate requirements. Interleave alternatives, repeat variable outcomes and balance order. Keep identities and expected winners from independent judges where possible. Check the same measure or panel against a plausible failure, a sound alternative and a sample of actual outputs. For taste, check that raters understand the question.
- Track each outcome with its case, conditions and source. Count missing outcomes, retries and total cost. Distinguish simulation, observation and opinion. Separate groups before pooling and count independent units. Uncertainty can leave a decision open. A practical tie needs evidence within the tolerance that matters.

When reviewing a consequential conclusion, give an independent reviewer the original evidence and ask what could overturn the decision. [Designing comparisons](references/designing-comparisons.md) covers selection, interactions, budgets, analysis and [who receives what](references/designing-comparisons.md#independent-review). Give the choice, its grounds, limits and what could change it. A plan suffices when the user wants a plan.

## Tools for particular comparisons

For agent or artifact trials, use the runtime’s [plan](references/trials.md#plan), [scenario](references/trials.md#scenario) and [check qualification](references/trials.md#qualifying-checks). Use a [CLI launcher](references/launching.md) or [host executor](references/trials.md#host-executor). [Two-stage trials](references/trials.md#two-stage-trials) test what a recipient does with an artifact. [Selection trials](references/trials.md#selection-trials) test discovery. Without Python, follow the [trial flow](references/trial-flow.md) directly. [Workspaces](references/workspaces.md) covers isolated copies outside the runtime.

For a visual report, see [presenting evidence](references/presenting-evidence.md), [Mermaid diagrams](references/mermaid-diagrams.md) and [visual verification](references/qualifying-visuals.md).
