---
name: split-testing
description: Choose between alternatives, or design, run and interpret comparisons. Covers everyday preferences, designs, bids, A/B tests, experiments, prompts, models and workflows.
compatibility: Requires the complete Agentic Design & Evaluation plugin. Optional runtime uses Python 3.9+ on Linux or macOS (Windows via WSL). Confinement needs bubblewrap on Linux. Without it use --sandbox none only for trusted tasks and disclose the limit.
---

# Split Testing

Start with the decision. Rule out options that fail a requirement, even if none remain. If facts or personal taste settle it, answer directly. If either works and the user wants a pick, choose one. To predict what others will prefer, use evidence about them.

Compare finished alternatives as people will use them, including setup, handoffs, failures and cost. To explain a cause, isolate the suspected difference. If changes may interact, compare the effect of one with the other present and absent. A winning package alone cannot tell you which part helped.

## When observations could change the decision

Run the comparison within the user's scope and budget. Stop at a plan when requested. If you cannot observe the outcome here, say what the available evidence supports and what remains open.

- Before observing, define what counts, how much difference would change the choice and when to stop. Derive tradeoffs from the decision maker’s needs. Leave unknown weights open. Include the incumbent and doing nothing where viable. Budget for setup, assessment and failed attempts. Reserve fresh cases for confirmation after screening.
- Check the outcome directly where possible. Test the measure on a realistic failure, a sound alternative and actual outputs. Fix a judge that gets known cases wrong before using its verdicts. Apply the same standard across options. Keep cases private if needed. Judge only stated or genuinely implied requirements. For taste, check that raters understand the question.
- Match cases, including ordinary successes and ones where intervention would hurt. Interleave alternatives, repeat variable outcomes and balance order. Start agent trials fresh, apart from other alternatives and hidden checks. Preserve prior state only when the task calls for it. Keep identities and preferred results from judges where possible.
- Record what reached each participant. Failed discovery counts for adoption. Unseen wording remains untested. Keep each observation with its case, conditions and source. Count independent units, missing outcomes, retries and cost. Compare within groups before pooling. Distinguish simulation, observation and opinion.

For a consequential decision, ask someone independent to challenge the criteria and setup against the original need. What could pass yet fail in use? What good alternative could be unfairly rejected? Have them [review the evidence](references/designing-comparisons.md#independent-review) before seeing your conclusion. [Designing comparisons](references/designing-comparisons.md) covers selection, interactions, budgets and analysis.

Give the choice, grounds, limits and what could change it. Call a practical tie only when the evidence rules out differences large enough to matter. Otherwise the decision may remain open.

## Tools for particular comparisons

For agent or artifact trials, use the runtime’s [plan](references/trials.md#plan), [scenario](references/trials.md#scenario) and [check qualification](references/trials.md#qualifying-checks). Use a [CLI launcher](references/launching.md) or [host executor](references/trials.md#host-executor). [Two-stage trials](references/trials.md#two-stage-trials) test what a recipient does with an artifact. [Selection trials](references/trials.md#selection-trials) test discovery. Without Python, follow the [trial flow](references/trial-flow.md) directly. [Workspaces](references/workspaces.md) covers isolated copies outside the runtime.

For a visual report, see [presenting evidence](references/presenting-evidence.md), [Mermaid diagrams](references/mermaid-diagrams.md) and [visual verification](references/qualifying-visuals.md).
