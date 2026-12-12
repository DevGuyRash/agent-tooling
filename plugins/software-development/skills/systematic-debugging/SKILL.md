---
name: systematic-debugging
description: "Use when a bug, failure, crash, hang, flaky test, unexpected output, or regression has an unknown cause: reproduction, falsifiable hypotheses, discriminating probes, and a fix of the cause. Excludes known-cause fixes."
---

# Systematic Debugging

This skill builds on the [Software Foundation](../software-foundation/SKILL.md) skill.

An unexplained failure gets a supported causal account before it gets a fix, and the fix is the smallest durable correction of that cause. Each probe changes what you believe; speculative fixes do not accumulate.

When users, data, or stability are being harmed now, contain first within the systems the request covers (roll back, isolate, disable a path), keep the evidence, and keep containment separate from diagnosis and repair.

- Capture the exact symptom (error, stack, failing assertion, observable effect), without exposing credentials or unrelated private data, with its environment, input, frequency, and a nearby case that works; an intermittent failure keeps its signature and occurrence conditions.
- Reproduce with the smallest faithful case when feasible, and check recent code, dependency, configuration, traffic, and environment changes that intersect the symptom.
- Compare the failing and working paths and find where their states first diverge, instrumenting only what distinguishes plausible causes.
- Choose a probe that distinguishes plausible causes. Isolate a variable for attribution or reproduce the combination when timing, load or configuration interact.
- A clean run proves a repair only when the probe deterministically discriminates; otherwise it shows only what its exposure (runs, schedules, seeds, load) could have caught. After the fix, the original reproducer runs clean.
- When repairs fail, set them aside as evidence. Before another attempt, verify which build and conditions the check exercised, then test the competing explanation the failed repairs left open. Reconsider the requirement if the evidence contradicts it.
- Fix the supported cause rather than the symptom; when a retry, timeout, or fallback is the right answer to an external condition, name the condition it handles. Temporary diagnostics come out unless you mean to keep them.

Read [difficult failures](references/difficult-failures.md) for intermittent, concurrent, distributed, environment-specific, or cross-component failures.
