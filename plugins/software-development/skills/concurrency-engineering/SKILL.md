---
name: concurrency-engineering
description: "Use when code in any language starts, bounds, cancels, or joins concurrent work, new or existing: tasks, threads, goroutines, coroutines, workers, callbacks, subprocesses, queues, locks, and shutdown. Excludes one-at-a-time async calls."
---

# Concurrency Engineering

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Follow the work from admission through its last possible effect. Identify who owns each task, worker, callback, queue or subprocess and when its captured state can be released. Respect the platform’s memory visibility, isolation, reentrancy and blocking semantics.

- Limit eager starts and queued work at their source. Nested fan-out shares downstream and memory budgets. Choose backpressure, buffering, rejection or dropping according to the caller’s contract.
- Decide which results survive an error. A batch collecting independent failures may need to continue. A fail-fast operation can stop admission while it cancels or drains siblings. Preserve the required ordering, primary cause and significant cleanup failures.
- For cancellation and shutdown, unblock waits and establish what has actually stopped. Caller wakeup, a dropped handle or direct-child exit can leave owned work running. Join it or transfer responsibility to an explicit supervisor before releasing state it can still reach.
- Test the transitions that could break the contract. Use controlled schedules, barriers or virtual time to expose cases such as a full queue on shutdown or a late callback after cancellation. One stress run cannot establish race freedom or liveness across schedules.

Read [lifecycle and cancellation](references/lifecycle-and-cancellation.md) for task ownership, cancellation, timeouts, cleanup, callbacks, subprocesses, or shutdown; [pressure and coordination](references/pressure-and-coordination.md) for queues, channels, streams, admission, backpressure, shared state, locks, actors, or deadlock; [parallelism and verification](references/parallelism-and-verification.md) for parallel algorithms, worker sizing, fairness, deterministic tests, races, or liveness evidence.
