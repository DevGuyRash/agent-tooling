---
name: performance-engineering
description: "Make code faster or leaner, design benchmarks and evaluate performance claims. For an unexplained slowdown, start with systematic-debugging. Add this skill when the request also calls for tuning or a performance target."
---

# Performance Engineering

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Start at the caller that needs the improvement. Identify the useful result, representative load and limiting resource. For an unexplained regression, isolate what changed before tuning. If no target was given, choose a measure that represents the request and establish the baseline.

Locate the cost before editing. A trace, a profile or an observable pattern such as one remote round trip per row can identify a candidate. Check how much of the caller's time or resource budget it can save. Preserve the unchanged implementation for comparison.

Compare complete outcomes under equivalent demand. Check the results and effects first. At the same offered load, count completions, retries, timeouts, rejections and errors. Faster survivors can hide dropped work. Check where time, memory or work moved.

Match build settings, input distribution, concurrency and warmup to actual use. Alternate runs where drift matters. Compare distributions for a tail target and several loads for capacity. Keep sample counts, variation and enough detail to reproduce the comparison. Limit a microbenchmark claim to the operation it measured.

Retain a change on evidence that it helps the requested outcome within the other constraints. If the result is unclear, say what comparison could settle it. Stop when the target holds or no supported candidate fits. For attribution, separate the parts that could change the decision, including combinations that may interact.

Use [measurement validity](references/measurement-validity.md) to design or interpret a benchmark, [growth and data structures](references/complexity-and-data-structures.md) for scale or allocation, [load and resources](references/load-parallelism-and-resources.md) for queues, tails or worker limits and [optimization mechanics](references/optimization-mechanics.md) once you know where the cost lies.
