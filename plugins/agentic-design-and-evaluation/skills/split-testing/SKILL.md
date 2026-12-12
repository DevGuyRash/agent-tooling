---
name: split-testing
description: Choose between alternatives or design, run and interpret comparisons. Covers everyday preferences, designs, bids, A/B tests, experiments, prompts, models and workflows.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional runtime uses Python 3.9+ on Linux or macOS (Windows via WSL). Confinement needs bubblewrap on Linux. Without it use --sandbox none only for trusted tasks and disclose the limit.
---

# Split Testing

Answer the decision the user faces. Constraints, taste or existing evidence may settle it immediately. If either option works and the user wants a pick, choose one. A claim about others’ preferences or comparative performance needs evidence about those people or outcomes.

Compare finished alternatives as people will use them, including setup, handoffs, failures and cost. To explain a cause, isolate the suspected difference. When one change may depend on another, compare the combinations that could reverse the choice. A winning package alone cannot tell you which part helped.

## When new observations could change the decision

- Decide what would rule an option out, what difference matters, how to judge it and when to stop. Include the incumbent or doing nothing where viable. Budget for setup, assessment and failed attempts. Reserve fresh cases for confirmation after screening.
- Check what each participant received. For adoption, failed discovery counts. For the effect of unseen instructions, the result is unknown. Use original inputs and fresh contexts where independence matters. Seek independent scrutiny of consequential criteria and setup.
- Compare on matched cases where possible. Include ordinary successes and cases where intervention would hurt. Interleave alternatives, repeat variable outcomes and balance presentation order. Check the same judge or measure against a plausible failure and a sound alternative. Hide identities where possible.
- Track each outcome with its case, conditions and source. Count missing outcomes, retries and total cost. Distinguish simulation, observation and opinion. Separate groups before pooling and count independent units. Uncertainty can leave a decision open. A practical tie needs evidence within the tolerance that matters.

[Designing comparisons](references/designing-comparisons.md) covers selection, interactions, limited budgets, raters and analysis. Give the choice, grounds and limits the decision needs. A plan suffices when the user wants a plan.

## Tools for particular comparisons

For agent or artifact trials, use the runtime’s [plan](references/trials.md#plan), [scenario](references/trials.md#scenario) and [check qualification](references/trials.md#qualifying-checks). Use a [CLI launcher](references/launching.md) or [host executor](references/trials.md#host-executor). [Two-stage trials](references/trials.md#two-stage-trials) test what a recipient does with an artifact. [Selection trials](references/trials.md#selection-trials) test discovery. Without Python, follow the [trial flow](references/trial-flow.md) directly. [Workspaces](references/workspaces.md) covers isolated copies outside the runtime.

For a visual report, see [presenting evidence](references/presenting-evidence.md), [Mermaid diagrams](references/mermaid-diagrams.md) and [visual verification](references/qualifying-visuals.md).
