---
name: split-testing
description: Compare alternatives or design, run or review a comparison. Use for recommendations, A/B tests, experiments, pilots, taste tests, bids, vendor selection, prompts, models, designs and everyday choices, using existing evidence, preferences or new trials.
compatibility: Requires the complete Agentic Design & Evaluation plugin. The optional trial runtime uses Python 3.9+ on Linux or macOS (Windows via WSL). Confinement needs bubblewrap on Linux. Without it use --sandbox none and report the limit.
---

# Split Testing

Give the decision the user needs. It can be conditional, a practical tie, rejection of all options, or an explanation of what remains unresolved. A plan alone serves a request for a plan.

**What would change the choice?** Use the decider’s purpose, constraints and preferences. If those or existing evidence settle it, answer directly. Where taste decides, say whose taste. If the user has no reason to prefer either, a simple choice can suffice. A personal recommendation needs no experiment to justify it as a preference. A claim about what people prefer or what works better needs observations of that outcome.

## Choosing evidence

Match the comparison to the decision. To choose a finished alternative, compare each as it would actually be used, including setup, handoffs and failures that affect the result. To diagnose a cause, isolate the suspected difference. If one change may depend on another, compare the relevant combinations. A winning package establishes little about which part helped. [Designing comparisons](references/designing-comparisons.md) covers interactions, cases, setup, judging and analysis.

Spend effort where results could change the choice. Before collecting new evidence, estimate the cost including people, materials, execution, retries and assessment. Decide what differences matter, which outcomes rule an option out, and when to stop. Start with the cheapest decisive observation. For a large comparison, specify what results justify each further stage and preserve fresh cases for confirmation. Stop when the choice is settled, more evidence cannot change it, or the budget runs out. Report unresolved uncertainty honestly.

## When collecting evidence

- Fix the alternatives, baselines, cases, independent units, measures, direction of benefit and decision rule before results. Separate requirements from preferences. Use the decider’s weights or show trade-offs. Check for a convincing failure that would pass, a sound alternative that would fail and a consequential omission. Keep scope gaps and later amendments visible.
- Check the real setup and what each participant received. Distinguish shared conditions, conditions specific to one alternative and steps under test. When adoption is the question, an installation or discovery failure counts. For a direct test of a component, a missing component leaves its effect unknown.
- Give separately assigned contributors fresh contexts and only the originals and authority their roles need. Keep the expected winner and other contributors’ answers out. Blind assessors to identity where possible and disclose limits. For costly or hard-to-reverse choices, independently challenge criteria and verify setup against originals. Seek different model families across design, execution and judgment when using models for those roles. If that independence is unavailable, limit the claim.
- Compare on matched cases, including ordinary successes and situations where intervention would hurt. Interleave alternatives and repeat variable behavior. Qualify checks against known successes, plausible failures and sampled real outputs. Prefer checks on actual outcomes. Use the same qualified judges across alternatives and balance presentation order. For taste, check that raters understand the attribute and scale. Disagreement is evidence.
- Keep each observation with its source, alternative, case, unit and conditions. Distinguish observed, judged and simulated results. Account for failures, missing outcomes and total cost. Read groups before pooling. Report counts with intervals where justified. A small or inconclusive difference cannot establish equivalence.

## Running a trial

For agent behavior or blind model assessment of artifacts, use the [trial runtime](references/trials.md) with a [launcher](references/launching.md) for an available command line, or its [host executor](references/trials.md#host-executor). Where Python is unavailable, follow the [trial flow](references/trial-flow.md) directly. For other questions, obtain the observations from the relevant people, records or measurements. [Workspaces](references/workspaces.md) covers isolated input copies outside the runtime.

If revisions keep moving the failure, reconsider the premise and the check. Passing the cases used to tune a solution establishes only performance on those cases. A separate review of the conclusion includes an independent attempt to disprove it from the original evidence.

Lead with the choice, its grounds, consequential limits and what could change it. A standalone report is optional. [Presenting evidence](references/presenting-evidence.md) covers the visual library.
