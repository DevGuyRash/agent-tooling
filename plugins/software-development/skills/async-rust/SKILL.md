---
name: async-rust
description: "Use for async Rust: runtimes, task ownership, overlapping awaits, cancellation at suspension points, backpressure, Send and 'static bounds, pinning, and blocking in executors. Composes with rust-development; excludes synchronous-only Rust."
---

# Async Rust

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Asynchronous Rust keeps its lifecycle, cancellation, and resource behavior correct under interleaving. The repository's runtime and version, executor topology, enabled features, test support, and chosen abstractions outrank generic async practice; add a second runtime or swap runtime primitives only when the request changes them.

You SHALL NOT retry a non-idempotent operation until a deduplication or reconciliation contract covers it.

- Know whether each future must be `Send`, may stay local, or crosses task or thread boundaries; keep borrowing futures local where possible, and require `'static` only at boundaries that retain the future.
- Distinguish a future driven by polling from a handle to work that can already run. Consecutive awaits can serialize lazy operations while spawned tasks overlap. Bound admission before spawning or starting eager work, and account for buffered inputs.
- Keep join handles or a supervised task set when outcomes matter. A detached task needs an owner for failures and shutdown. Check the runtime’s behavior when a handle is dropped.
- Never hold a synchronous lock guard across `.await` unless that guard and critical section are designed for it.
- At each suspension point where the owner may drop or abort the future, identify the state already mutated, resources held, and externally visible effects; keep multi-step transitions restartable, guarded, or completed by an owner that outlives the waiting future, and skip cancellation machinery where ownership proves the future cannot be abandoned.
- Check what a timeout owns. Dropping an owned future can stop polling it. Timing out a borrowed future or join handle can leave the underlying work available or running. Account for external effects already started.
- Whether filesystem, DNS, compression, foreign calls, CPU-heavy loops, and synchronization block depends on the runtime and platform actually used, since async syntax does not make an operation nonblocking.
- Genuinely blocking or CPU-heavy work goes through the repository's established blocking boundary, keeping that boundary's queue, cancellation, and shutdown contract.
- Futures stay concrete by default, and an async trait, boxed future, manual pin, or stream appears where a present caller needs it.
- Changes to `Send`, `Sync`, cancellation, ordering, buffering, or wake behavior are API changes.
- Exercise the relevant transitions with controlled scheduling or paused time where supported. Probe a cancellation after partial progress when rollback, ordering or shutdown depends on it.
- A clean result from a configured concurrency-model tool is evidence, not proof for every schedule.

Read [cancellation and lifecycle](references/cancellation-and-lifecycle.md) for `select`, timeouts, retries, spawned work, streams, bounded queues, or graceful shutdown, and [Send, runtime, and tests](references/send-runtime-and-tests.md) for `Send` or `'static` failures, isolating blocking work, choosing runtime boundaries, or writing async tests.
