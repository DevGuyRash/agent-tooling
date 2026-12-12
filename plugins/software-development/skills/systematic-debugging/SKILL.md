---
name: systematic-debugging
description: "Use when a bug, failure, crash, hang, flaky test, unexpected output, or regression has an unknown cause: reproduction, falsifiable hypotheses, discriminating probes, and a fix of the cause. Excludes known-cause fixes."
---

# Systematic Debugging

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

For an unexplained failure, find evidence that distinguishes the cause from plausible alternatives. If harm is ongoing, contain it within the authorized scope while preserving evidence for diagnosis.

Capture the symptom and its conditions without exposing private data. Compare a failing path with a nearby working one. A small reproducer helps when it keeps the relevant inputs, timing, load and environment. Probe where the paths first diverge. Isolate a suspected variable or reproduce the combination when causes interact.

Repair the supported cause. A retry or fallback needs a specific external condition it can safely handle. If a fix fails, preserve the evidence, remove speculative changes and check which build and conditions the probe actually exercised before trying another explanation.

Replay the original failure and check the neighboring success. For an intermittent defect, report the exposure and remaining uncertainty. A single clean run may also occur on the broken version.

Read [difficult failures](references/difficult-failures.md) for intermittent, concurrent, distributed, environment-specific, or cross-component failures.
