---
name: async-rust
description: "Use for async Rust: runtimes, task ownership, overlapping awaits, cancellation at suspension points, backpressure, Send and 'static bounds, pinning, and blocking in executors. Composes with rust-development; excludes synchronous-only Rust."
---

# Async Rust

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Follow each operation from its first poll or eager start to its last possible effect. Use the runtime, features and executor already selected by the crate. Keep borrowing futures local when possible. Determine `Send`, `'static` and pinning requirements at the boundary that actually retains or moves the future.

- Distinguish a lazy future from a handle to running work. Consecutive awaits can serialize lazy requests. Bound admission before spawning tasks and keep a handle or supervisor for every outcome that matters.
- At a suspension point where the owner can abandon work, check what has already changed. Keep partial progress somewhere the next attempt can resume, roll it back, or give completion to an owner that outlives the wait. Do not repeat a non-idempotent effect after an ambiguous failure without deduplication or reconciliation.
- Check what a timeout owns. Dropping a borrowed future or a join handle can leave the operation running. When shutdown requires completion, wait for a terminal result before releasing shared state. A blocking task that has already started may continue after abort.
- Release synchronous guards before suspending unless designed for that use. Check whether the actual call blocks an executor worker. Use the project's blocking boundary for blocking or sustained CPU work, including its queue and shutdown policy.

Test cancellation after partial progress and ordinary completion using controlled scheduling when either can change the result. Observe task errors. Treat changes to mobility, ordering, wakeups and cancellation as caller-visible behavior.

Read [cancellation and lifecycle](references/cancellation-and-lifecycle.md) for `select`, timeouts, retries, spawned work, streams, bounded queues, or graceful shutdown, and [Send, runtime, and tests](references/send-runtime-and-tests.md) for `Send` or `'static` failures, isolating blocking work, choosing runtime boundaries, or writing async tests.
