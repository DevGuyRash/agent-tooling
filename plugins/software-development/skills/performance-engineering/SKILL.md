---
name: performance-engineering
description: "Benchmark, tune or review a stated performance target or claim for latency, throughput, CPU, memory, I/O or cost. An unexplained slowdown alone calls for diagnosis first."
---

# Performance Engineering

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Tie a target or claim to a metric, workload and threshold that would change the decision. For an unexplained slowdown, first establish what changed and under which conditions. A profile can localize a cost without proving that optimizing it improves the user’s experience.

Compare the complete change with the unchanged system under equivalent useful work. Match input distribution, scale, concurrency, cold or warm state and environment. When queues matter, count offered, completed, rejected, timed-out and failed work. Preserve correctness and check for cost shifted to another stage or resource.

Measure the outcome at its actual boundary. Use latency distributions for a tail target, scaling runs for capacity, and a microbenchmark to isolate a hot operation. Keep the measurements and conditions needed to reproduce them. Interleave repeats where noise or drift could change the decision.

For attribution, vary the suspected cause. If two changes might interact, include the combination and the parts that would change the recommendation. Keep negative results. Stop tuning once the target holds or no supported candidate fits the constraints.

Read [measurement validity](references/measurement-validity.md) before designing a new benchmark, comparing noisy results, measuring JIT or managed runtimes, or turning a microbenchmark into a system-level claim; [complexity and data structures](references/complexity-and-data-structures.md) when the result depends on input growth, repeated passes, allocation shape, or choosing a data structure or algorithm; [load, parallelism, and resources](references/load-parallelism-and-resources.md) for queues, tail latency, async or parallel execution, worker counts, contention, topology, or a CPU, memory, storage, filesystem, or network ceiling; [optimization mechanics](references/optimization-mechanics.md) only after evidence localizes cost and you need language-neutral candidate mechanisms.
